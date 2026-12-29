"""Hardened Pixel Office HTTP/SSE web server with real LLM streaming, Ollama support, deliverables, and tools."""

from __future__ import annotations

import http.server
import json
import mimetypes
import os
import queue
import re
import socket
import socketserver
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .catalog import COMMAND_TO_AGENT, COMMAND_TO_SLUG, PIPELINES, resolve_pipeline_key
from .paths import ensure_utf8_stdio, get_assets_root, get_status_file, load_dotenv_if_present
from .tools_engine import (
    audit_seo_url,
    calculate_cfo_metrics,
    check_brand_domains,
    safe_urlopen,
    validate_public_url,
)
from .workflow_manager import (
    BEHAVIOR_RULES,
    BEHAVIOR_RULES_EN,
    WorkflowManager,
    delete_custom_agent,
    delete_deliverable,
    get_brand_profile,
    get_custom_agent,
    get_deliverable,
    get_last_local_event_ts,
    list_custom_agents,
    list_deliverables,
    log_agent_action,
    read_agent_status,
    register_action_listener,
    resolve_agent_name_from_slug,
    save_custom_agent,
    save_deliverable,
    set_brand_profile,
    update_deliverable_status,
)

ensure_utf8_stdio()
load_dotenv_if_present()

# ==============================================================================
# SERVER-SENT EVENTS (SSE) EVENT BUS + CROSS-PROCESS FILE WATCHER
# ==============================================================================

SSE_CLIENTS: list[queue.Queue[dict[str, Any]]] = []
SSE_LOCK = threading.Lock()
_QUIET_LOGS = False
_WATCHER_STARTED = False

_ALLOWED_ORIGIN_RE = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")

# Approximate pricing USD per 1M tokens (input, output) for cost badge
_MODEL_PRICING: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "o4-mini": (1.10, 4.40),
    "o3-mini": (1.10, 4.40),
    "claude-sonnet-4-20250514": (3.00, 15.00),
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-3-5-haiku-20241022": (0.80, 4.00),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate approximate USD cost from token usage."""
    in_rate, out_rate = _MODEL_PRICING.get(model, (0.0, 0.0))
    return round((input_tokens * in_rate + output_tokens * out_rate) / 1_000_000, 6)


def broadcast_sse(event_data: dict[str, Any]) -> None:
    """Broadcast event data to all connected SSE browser clients."""
    with SSE_LOCK:
        dead_clients = []
        for q in list(SSE_CLIENTS):
            try:
                q.put_nowait(event_data)
            except Exception:
                dead_clients.append(q)
        for q in dead_clients:
            if q in SSE_CLIENTS:
                SSE_CLIENTS.remove(q)


register_action_listener(broadcast_sse)


def _start_status_file_watcher() -> None:
    """Watch ~/.ada-turbo/agent_status.json for updates written by external MCP processes."""
    global _WATCHER_STARTED
    if _WATCHER_STARTED:
        return
    _WATCHER_STARTED = True

    def _watch() -> None:
        last_seen_ts = 0.0
        status_path = get_status_file()
        try:
            init = read_agent_status()
            last_seen_ts = float(init.get("timestamp", 0.0) or 0.0)
        except Exception:
            pass

        while True:
            time.sleep(0.4)
            try:
                if not status_path.exists():
                    continue
                data = read_agent_status()
                ts = float(data.get("timestamp", 0.0) or 0.0)
                if ts > last_seen_ts:
                    last_seen_ts = ts
                    # Skip events already broadcast in-process by log_agent_action
                    if abs(ts - get_last_local_event_ts()) < 1e-6:
                        continue
                    hist = data.get("history", [])
                    if hist:
                        latest = hist[0]
                        broadcast_sse(
                            {
                                "type": "agent_action",
                                "agent": latest.get("agent"),
                                "agent_slug": latest.get("agent_slug"),
                                "command": latest.get("command", ""),
                                "task": latest.get("task", ""),
                                "status": latest.get("status", "started"),
                                "deliverable_id": latest.get("deliverable_id"),
                                "timestamp": ts,
                            }
                        )
            except Exception:
                pass

    t = threading.Thread(target=_watch, daemon=True, name="ada-status-watcher")
    t.start()


# ==============================================================================
# PORT UTILS
# ==============================================================================

def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            return s.connect_ex((host, port)) == 0
    except Exception:
        return False


def find_free_port(start_port: int = 8000, max_tries: int = 50, host: str = "127.0.0.1") -> int:
    for port in range(start_port, start_port + max_tries):
        if not is_port_in_use(port, host=host):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind((host, port))
                    return port
            except OSError:
                continue
    return start_port


# ==============================================================================
# LLM PROVIDER RESOLUTION & STREAMING HELPERS
# ==============================================================================

def _resolve_api_key(provider: str, payload_key: str) -> str:
    key = (payload_key or "").strip()
    if key:
        return key
    env_map = {
        "gemini": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        "openai": ("OPENAI_API_KEY",),
        "anthropic": ("ANTHROPIC_API_KEY",),
        "ollama": ("ADA_LLM_API_KEY",),
        "custom": ("ADA_LLM_API_KEY", "OPENAI_API_KEY"),
    }
    for var in env_map.get(provider, ()):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    return ""


def _resolve_base_url(provider: str, payload_url: str) -> str:
    raw = (payload_url or "").strip()
    if not raw:
        raw = os.environ.get("ADA_LLM_BASE_URL", "").strip()
    if not raw:
        raw = "http://localhost:11434/v1" if provider == "ollama" else "https://api.openai.com/v1"
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Invalid base URL scheme '{parsed.scheme}'. Use http or https.")
    return raw.rstrip("/")


def _iter_sse_lines(response: Any) -> Iterator[str]:
    """Yield decoded SSE data payloads from an urllib HTTP response."""
    for raw_line in response:
        line = raw_line.decode("utf-8", errors="replace").strip()
        if line.startswith("data:"):
            yield line[5:].strip()


def _stream_llm_events(
    *,
    provider: str,
    api_key: str,
    model: str,
    base_url: str,
    system_prompt: str,
    user_prompt: str,
    agent_name: str,
    agent_slug: str,
    komut: str,
    gorev: str,
    lang: str,
) -> Iterator[dict[str, Any]]:
    """Yield normalized SSE event dicts: delta, usage, done, error."""
    if provider == "builtin" or (provider in ("gemini", "openai", "anthropic") and not api_key):
        out = WorkflowManager().generate_agent_output(agent_slug, agent_name, komut, gorev, lang=lang)
        lines = out.splitlines(keepends=True)
        for chunk in lines:
            yield {"type": "delta", "text": chunk}
            time.sleep(0.012)
        usage = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        yield {"type": "usage", "usage": usage}
        yield {"type": "done", "output": out, "provider": "builtin", "model": "local-template-engine", "usage": usage}
        return

    full_parts: list[str] = []
    in_tok = 0
    out_tok = 0

    if provider == "gemini":
        model_name = model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:streamGenerateContent?alt=sse"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 4096},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            for data_str in _iter_sse_lines(resp):
                if not data_str or data_str == "[DONE]":
                    continue
                obj = json.loads(data_str)
                candidates = obj.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for p in parts:
                        txt = p.get("text", "")
                        if txt:
                            full_parts.append(txt)
                            yield {"type": "delta", "text": txt}
                um = obj.get("usageMetadata") or {}
                if um:
                    in_tok = int(um.get("promptTokenCount", in_tok) or in_tok)
                    out_tok = int(um.get("candidatesTokenCount", out_tok) or out_tok)
        used_model = model_name

    elif provider in ("openai", "ollama", "custom"):
        if provider == "openai":
            model_name = model or "gpt-4.1-mini"
            url = "https://api.openai.com/v1/chat/completions"
        else:
            model_name = model or ("llama3.2" if provider == "ollama" else "gpt-4.1-mini")
            root = _resolve_base_url(provider, base_url)
            url = f"{root}/chat/completions"

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": model_name,
            "stream": True,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
        }
        if provider == "openai":
            payload["stream_options"] = {"include_usage": True}

        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=90) as resp:
            for data_str in _iter_sse_lines(resp):
                if not data_str or data_str == "[DONE]":
                    continue
                obj = json.loads(data_str)
                choices = obj.get("choices", [])
                if choices:
                    txt = choices[0].get("delta", {}).get("content", "") or ""
                    if txt:
                        full_parts.append(txt)
                        yield {"type": "delta", "text": txt}
                um = obj.get("usage") or {}
                if um:
                    in_tok = int(um.get("prompt_tokens", in_tok) or in_tok)
                    out_tok = int(um.get("completion_tokens", out_tok) or out_tok)
        used_model = model_name

    elif provider == "anthropic":
        model_name = model or "claude-sonnet-4-20250514"
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": model_name,
            "max_tokens": 4096,
            "stream": True,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            for data_str in _iter_sse_lines(resp):
                if not data_str:
                    continue
                obj = json.loads(data_str)
                etype = obj.get("type", "")
                if etype == "content_block_delta":
                    txt = obj.get("delta", {}).get("text", "")
                    if txt:
                        full_parts.append(txt)
                        yield {"type": "delta", "text": txt}
                elif etype == "message_start":
                    um = obj.get("message", {}).get("usage", {})
                    in_tok = int(um.get("input_tokens", in_tok) or in_tok)
                elif etype == "message_delta":
                    um = obj.get("usage", {})
                    out_tok = int(um.get("output_tokens", out_tok) or out_tok)
        used_model = model_name
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")

    full_text = "".join(full_parts)
    usage = {
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": estimate_cost_usd(used_model, in_tok, out_tok),
    }
    yield {"type": "usage", "usage": usage}
    yield {"type": "done", "output": full_text, "provider": provider, "model": used_model, "usage": usage}


def _call_llm_sync(
    *,
    provider: str,
    api_key: str,
    model: str,
    base_url: str,
    system_prompt: str,
    user_prompt: str,
    agent_name: str,
    agent_slug: str,
    komut: str,
    gorev: str,
    lang: str,
) -> dict[str, Any]:
    """Non-streaming LLM call returning {output, provider, model, usage}."""
    if provider == "builtin" or (provider in ("gemini", "openai", "anthropic") and not api_key):
        out = WorkflowManager().generate_agent_output(agent_slug, agent_name, komut, gorev, lang=lang)
        return {
            "output": out,
            "provider": "builtin",
            "model": "local-template-engine",
            "usage": {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0},
        }

    in_tok = 0
    out_tok = 0

    if provider == "gemini":
        model_name = model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 4096},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
        candidates = res_data.get("candidates", [])
        if not candidates or "content" not in candidates[0]:
            raise ValueError(f"Gemini returned empty response: {res_data}")
        text_out = "".join(p.get("text", "") for p in candidates[0]["content"].get("parts", []))
        um = res_data.get("usageMetadata") or {}
        in_tok = int(um.get("promptTokenCount", 0) or 0)
        out_tok = int(um.get("candidatesTokenCount", 0) or 0)
        used_model = model_name

    elif provider in ("openai", "ollama", "custom"):
        if provider == "openai":
            model_name = model or "gpt-4.1-mini"
            url = "https://api.openai.com/v1/chat/completions"
        else:
            model_name = model or ("llama3.2" if provider == "ollama" else "gpt-4.1-mini")
            root = _resolve_base_url(provider, base_url)
            url = f"{root}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=60) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
        choices = res_data.get("choices", [])
        if not choices or "message" not in choices[0]:
            raise ValueError(f"OpenAI-compatible provider returned empty response: {res_data}")
        text_out = choices[0]["message"].get("content", "") or ""
        um = res_data.get("usage") or {}
        in_tok = int(um.get("prompt_tokens", 0) or 0)
        out_tok = int(um.get("completion_tokens", 0) or 0)
        used_model = model_name

    elif provider == "anthropic":
        model_name = model or "claude-sonnet-4-20250514"
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": model_name,
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
        text_out = "".join(
            c.get("text", "") for c in res_data.get("content", []) if c.get("type") == "text"
        )
        um = res_data.get("usage") or {}
        in_tok = int(um.get("input_tokens", 0) or 0)
        out_tok = int(um.get("output_tokens", 0) or 0)
        used_model = model_name
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")

    return {
        "output": text_out,
        "provider": provider,
        "model": used_model,
        "usage": {
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_usd": estimate_cost_usd(used_model, in_tok, out_tok),
        },
    }


# ==============================================================================
# HARDENED HTTP & SSE REQUEST HANDLER
# ==============================================================================

class OfficeHTTPRequestHandler(http.server.BaseHTTPRequestHandler):
    """Hardened handler with localhost-only CORS and strict static asset allowlist."""

    def __init__(self, *args: Any, **kwargs: Any):
        self.assets_root = get_assets_root().resolve()
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        if _QUIET_LOGS:
            return
        super().log_message(format, *args)

    def _set_cors_headers(self) -> None:
        origin = self.headers.get("Origin", "")
        if origin and _ALLOWED_ORIGIN_RE.match(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, x-api-key")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")

    def _send_json(self, data: Any, status_code: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", 0) or 0)
        if length <= 0:
            return {}
        if length > 5 * 1024 * 1024:
            raise ValueError("Payload too large (max 5 MiB)")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/favicon.ico":
            self.send_response(204)
            self._set_cors_headers()
            self.end_headers()
            return
        if path == "/api/events":
            self._handle_sse()
        elif path == "/api/status":
            self._send_json({**read_agent_status(), "version": __version__})
        elif path == "/api/output":
            self._handle_output(parsed.query)
        elif path == "/api/commands":
            lang = parse_qs(parsed.query).get("lang", ["tr"])[0].lower()
            self._send_json(WorkflowManager().get_commands_list(lang=lang))
        elif path == "/api/pipelines":
            lang = parse_qs(parsed.query).get("lang", ["tr"])[0].lower()
            self._send_json(WorkflowManager().get_pipelines_list(lang=lang))
        elif path == "/api/rules":
            lang = parse_qs(parsed.query).get("lang", ["tr"])[0].lower()
            self._send_json({"rules": BEHAVIOR_RULES_EN if lang == "en" else BEHAVIOR_RULES})
        elif path == "/api/brand":
            content, bpath = get_brand_profile()
            self._send_json({"content": content, "path": str(bpath) if bpath else None})
        elif path == "/api/custom-agents":
            self._send_json(list_custom_agents())
        elif path.startswith("/api/custom-agents/"):
            slug = path[len("/api/custom-agents/") :].strip("/")
            item = get_custom_agent(slug)
            if not item:
                self._send_json({"error": "Custom agent not found"}, 404)
                return
            self._send_json(item)
        elif path == "/api/ai-env-status":
            self._send_json(
                {
                    "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
                    "openai": bool(os.environ.get("OPENAI_API_KEY")),
                    "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY")),
                    "custom_base_url": bool(os.environ.get("ADA_LLM_BASE_URL")),
                }
            )
        elif path == "/api/deliverables":
            st = parse_qs(parsed.query).get("status", [""])[0] or None
            self._send_json(list_deliverables(limit=50, status=st))
        elif path.startswith("/api/deliverables/") and path.endswith("/download"):
            did = path[len("/api/deliverables/") : -len("/download")].strip("/")
            item = get_deliverable(did)
            if not item:
                self._send_json({"error": "Deliverable not found"}, 404)
                return
            md_bytes = item.get("markdown", "").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{item["filename"]}"')
            self.send_header("Content-Length", str(len(md_bytes)))
            self._set_cors_headers()
            self.end_headers()
            self.wfile.write(md_bytes)
        elif path.startswith("/api/deliverables/"):
            did = path[len("/api/deliverables/") :].strip("/")
            item = get_deliverable(did)
            if not item:
                self._send_json({"error": "Deliverable not found"}, 404)
                return
            self._send_json(item)
        elif path == "/api/config":
            self._handle_config()
        elif path.startswith("/api/reference/"):
            slug = path[len("/api/reference/") :]
            lang = parse_qs(parsed.query).get("lang", ["tr"])[0].lower()
            content = WorkflowManager().load_reference(slug, lang=lang)
            if content.startswith("[HATA]"):
                self._send_json({"error": content}, 400)
                return
            self._send_json({"slug": slug, "content": content})
        else:
            self._serve_static_allowlisted(path)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/trigger":
            self._handle_trigger()
        elif path == "/api/workflow":
            self._handle_workflow()
        elif path == "/api/pipeline":
            self._handle_pipeline()
        elif path == "/api/pipeline-stream":
            self._handle_pipeline_stream()
        elif path == "/api/llm-generate":
            self._handle_llm_generate()
        elif path == "/api/llm-stream":
            self._handle_llm_stream()
        elif path == "/api/llm-test":
            self._handle_llm_test()
        elif path == "/api/brand":
            self._handle_brand_save()
        elif path == "/api/custom-agents":
            self._handle_custom_agent_save()
        elif path == "/api/deliverables":
            self._handle_deliverable_create()
        elif path == "/api/export-webhook":
            self._handle_export_webhook()
        elif path == "/api/tools/cfo":
            self._handle_tool_cfo()
        elif path == "/api/tools/seo":
            self._handle_tool_seo()
        elif path == "/api/tools/domain":
            self._handle_tool_domain()
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_PATCH(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/api/deliverables/"):
            did = path[len("/api/deliverables/") :].strip("/")
            try:
                data = self._read_json_body()
                updated = update_deliverable_status(did, str(data.get("status", "")))
                if not updated:
                    self._send_json({"error": "Deliverable not found"}, 404)
                    return
                self._send_json(updated)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
        else:
            self._send_json({"error": "Not found"}, 404)

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/api/deliverables/"):
            did = path[len("/api/deliverables/") :].strip("/")
            if not delete_deliverable(did):
                self._send_json({"error": "Deliverable not found"}, 404)
                return
            self._send_json({"deleted": True, "id": did})
        elif path.startswith("/api/custom-agents/"):
            slug = path[len("/api/custom-agents/") :].strip("/")
            try:
                if not delete_custom_agent(slug):
                    self._send_json({"error": "Custom agent not found"}, 404)
                    return
                self._send_json({"deleted": True, "slug": slug})
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
        else:
            self._send_json({"error": "Not found"}, 404)

    def _serve_static_allowlisted(self, req_path: str) -> None:
        """Strictly allowlist public UI assets; block source code, .git, secrets, and traversal."""
        if req_path in ("", "/"):
            rel_path = "index.html"
        else:
            rel_path = req_path.lstrip("/")

        # Reject path traversal or backslashes
        if ".." in rel_path or "\\" in rel_path or rel_path.startswith("."):
            self._send_json({"error": "Forbidden"}, 403)
            return

        allowed = (
            rel_path == "index.html"
            or rel_path.startswith("static/")
            or (rel_path.startswith("animasyonlar/anim/") and rel_path.endswith("_strip.png"))
            or rel_path.startswith("docs/assets/")
        )
        if not allowed:
            self._send_json({"error": "Forbidden"}, 403)
            return

        target = (self.assets_root / rel_path).resolve()
        try:
            target.relative_to(self.assets_root)
        except ValueError:
            self._send_json({"error": "Forbidden"}, 403)
            return

        if not target.is_file():
            self._send_json({"error": "Not found"}, 404)
            return

        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif target.suffix == ".json":
            ctype = "application/json; charset=utf-8"

        try:
            data = target.read_bytes()
        except OSError:
            self._send_json({"error": "Read failed"}, 500)
            return

        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        if rel_path.startswith("static/sprite_atlas") or rel_path.endswith("_strip.png"):
            self.send_header("Cache-Control", "public, max-age=86400")
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(data)

    def _handle_sse(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "keep-alive")
        self._set_cors_headers()
        self.end_headers()

        client_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=100)
        with SSE_LOCK:
            SSE_CLIENTS.append(client_queue)

        try:
            init_msg = json.dumps({"type": "connected", "timestamp": time.time()})
            self.wfile.write(f"data: {init_msg}\n\n".encode("utf-8"))
            self.wfile.flush()

            while True:
                try:
                    event_data = client_queue.get(timeout=15.0)
                    msg = json.dumps(event_data, ensure_ascii=False)
                    self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass
        finally:
            with SSE_LOCK:
                if client_queue in SSE_CLIENTS:
                    SSE_CLIENTS.remove(client_queue)

    def _handle_output(self, query_str: str) -> None:
        query = parse_qs(query_str)
        agent_slug = query.get("agent", [""])[0]
        command = query.get("command", [""])[0]
        task = query.get("task", [""])[0]
        lang = query.get("lang", ["tr"])[0].lower()
        name = resolve_agent_name_from_slug(agent_slug)
        try:
            markdown_content = WorkflowManager().generate_agent_output(
                agent_slug, name, command, task, lang=lang
            )
            self._send_json({"markdown": markdown_content})
        except Exception as exc:
            self._send_json({"error": str(exc)}, 500)

    def _handle_trigger(self) -> None:
        try:
            data = self._read_json_body()
            agent = str(data.get("agent", "")).strip()
            if not agent:
                self._send_json({"error": "agent is required"}, 400)
                return
            log_agent_action(
                agent,
                str(data.get("command", "")),
                str(data.get("task", "")),
                status=str(data.get("status", "started")),
                deliverable_id=data.get("deliverable_id"),
            )
            self._send_json({"success": True})
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_workflow(self) -> None:
        try:
            data = self._read_json_body()
            komut = str(data.get("komut", ""))
            gorev = str(data.get("gorev", ""))
            lang = str(data.get("lang", "tr")).lower()
            full_ref = bool(data.get("full_reference", False))
            result = WorkflowManager().get_workflow(
                komut, gorev, log_action=True, lang=lang, full_reference=full_ref
            )
            self._send_json({"workflow": result})
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_pipeline(self) -> None:
        try:
            data = self._read_json_body()
            senaryo = str(data.get("pipeline", data.get("senaryo", "")))
            gorev = str(data.get("gorev", ""))
            lang = str(data.get("lang", "tr")).lower()
            res = WorkflowManager().get_pipeline_workflow(senaryo, gorev, lang=lang, log_action=True)
            if "error" in res:
                self._send_json(res, 400)
                return
            self._send_json(res)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_brand_save(self) -> None:
        try:
            data = self._read_json_body()
            content = str(data.get("content", ""))
            scope = "global" if data.get("scope") == "global" else "project"
            target = set_brand_profile(content, scope=scope)
            self._send_json({"saved": True, "path": str(target)})
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_custom_agent_save(self) -> None:
        try:
            data = self._read_json_body()
            slug = str(data.get("slug", ""))
            content = str(data.get("content", ""))
            scope = "global" if data.get("scope") == "global" else "project"
            saved = save_custom_agent(slug, content, scope=scope)
            self._send_json(saved, 201)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, 400)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 500)

    def _handle_llm_test(self) -> None:
        """Lightweight provider connectivity check (never echoes or leaks API keys)."""
        try:
            data = self._read_json_body()
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)
            return

        provider = str(data.get("provider", "builtin")).lower()
        api_key = _resolve_api_key(provider, str(data.get("apiKey", "")))
        model = str(data.get("model", "")).strip()
        base_url = str(data.get("baseUrl", "")).strip()

        t0 = time.monotonic()
        if provider == "builtin":
            self._send_json(
                {
                    "ok": True,
                    "provider": "builtin",
                    "model": "local-template-engine",
                    "latency_ms": 0,
                    "detail": "Built-in template engine ready",
                }
            )
            return

        try:
            if provider == "gemini":
                if not api_key:
                    self._send_json({"ok": False, "provider": provider, "error": "API key required"}, 400)
                    return
                req = urllib.request.Request(
                    "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                    headers={"x-goog-api-key": api_key, "User-Agent": f"ADA-Turbo/{__version__}"},
                )
                used_model = model or "gemini-2.5-flash"
            elif provider == "openai":
                if not api_key:
                    self._send_json({"ok": False, "provider": provider, "error": "API key required"}, 400)
                    return
                req = urllib.request.Request(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {api_key}", "User-Agent": f"ADA-Turbo/{__version__}"},
                )
                used_model = model or "gpt-4.1-mini"
            elif provider == "anthropic":
                if not api_key:
                    self._send_json({"ok": False, "provider": provider, "error": "API key required"}, 400)
                    return
                req = urllib.request.Request(
                    "https://api.anthropic.com/v1/models",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "User-Agent": f"ADA-Turbo/{__version__}",
                    },
                )
                used_model = model or "claude-sonnet-4-20250514"
            elif provider in ("ollama", "custom"):
                root = _resolve_base_url(provider, base_url)
                headers = {"User-Agent": f"ADA-Turbo/{__version__}"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                req = urllib.request.Request(f"{root}/models", headers=headers)
                used_model = model or ("llama3.2" if provider == "ollama" else "custom")
            else:
                self._send_json({"ok": False, "provider": provider, "error": f"Unknown provider: {provider}"}, 400)
                return

            with urllib.request.urlopen(req, timeout=10) as resp:
                status_code = getattr(resp, "status", 200)
            latency_ms = int((time.monotonic() - t0) * 1000)
            self._send_json(
                {
                    "ok": 200 <= status_code < 300,
                    "provider": provider,
                    "model": used_model,
                    "latency_ms": latency_ms,
                    "detail": f"HTTP {status_code}",
                }
            )
        except urllib.error.HTTPError as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            self._send_json(
                {
                    "ok": False,
                    "provider": provider,
                    "latency_ms": latency_ms,
                    "error": f"HTTP {exc.code}",
                },
                502,
            )
        except ValueError as exc:
            self._send_json({"ok": False, "provider": provider, "error": str(exc)}, 400)
        except Exception as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            safe_msg = str(exc)
            if api_key:
                safe_msg = safe_msg.replace(api_key, "***")
            self._send_json(
                {
                    "ok": False,
                    "provider": provider,
                    "latency_ms": latency_ms,
                    "error": safe_msg,
                },
                502,
            )

    def _handle_deliverable_create(self) -> None:
        try:
            data = self._read_json_body()
            saved = save_deliverable(
                agent=str(data.get("agent", "Müdür")),
                agent_slug=str(data.get("agent_slug", "")),
                command=str(data.get("command", "/mudur")),
                task=str(data.get("task", "")),
                markdown=str(data.get("markdown", "")),
                provider=str(data.get("provider", "manual")),
                model=str(data.get("model", "")),
                status=str(data.get("status", "draft")),
            )
            self._send_json(saved, 201)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_export_webhook(self) -> None:
        try:
            data = self._read_json_body()
            webhook_url = str(data.get("webhookUrl", "")).strip()
            did = str(data.get("deliverableId", "")).strip()
            markdown = str(data.get("markdown", "")).strip()
            title = str(data.get("title", "ADA Turbo Deliverable")).strip()

            ok, reason = validate_public_url(webhook_url)
            if not ok:
                self._send_json({"error": f"Invalid webhook URL: {reason}"}, 400)
                return
            if did and not markdown:
                item = get_deliverable(did)
                if not item:
                    self._send_json({"error": "Deliverable not found"}, 404)
                    return
                markdown = item.get("markdown", "")
                title = f"{item.get('agent', 'ADA')} ({item.get('command', '')})"

            if not markdown:
                self._send_json({"error": "No content to export"}, 400)
                return

            # Format cleanly for Discord, Slack, or generic JSON webhook
            host = (urlparse(webhook_url).hostname or "").lower()
            if "discord.com" in host or "discordapp.com" in host:
                body = {"content": f"**{title}**\n{markdown[:1900]}"}
            elif "hooks.slack.com" in host:
                body = {"text": f"*{title}*\n{markdown[:3500]}"}
            else:
                body = {"title": title, "markdown": markdown, "source": "ada-turbo-ai-mcp"}

            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": f"ADA-Turbo/{__version__}"},
            )
            with safe_urlopen(req, timeout=15) as resp:
                self._send_json({"sent": True, "status": getattr(resp, "status", 200)})
        except urllib.error.HTTPError as exc:
            self._send_json({"error": f"Webhook HTTP {exc.code}"}, 502)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 500)

    def _handle_tool_cfo(self) -> None:
        try:
            data = self._read_json_body()
            res = calculate_cfo_metrics(str(data.get("mode", "runway")), data.get("data", {}))
            self._send_json(res)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_tool_seo(self) -> None:
        try:
            data = self._read_json_body()
            res = audit_seo_url(str(data.get("url", "")))
            self._send_json(res, 400 if "error" in res and res.get("http_status") is None else 200)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_tool_domain(self) -> None:
        try:
            data = self._read_json_body()
            names = data.get("names", [])
            if isinstance(names, str):
                names = [x.strip() for x in names.split(",") if x.strip()]
            res = check_brand_domains(names, tlds=data.get("tlds"))
            self._send_json(res)
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)

    def _handle_llm_generate(self) -> None:
        try:
            data = self._read_json_body()
            provider = str(data.get("provider", "builtin")).lower()
            api_key = _resolve_api_key(provider, str(data.get("apiKey", "")))
            model = str(data.get("model", "")).strip()
            base_url = str(data.get("baseUrl", "")).strip()
            komut = str(data.get("komut", ""))
            gorev = str(data.get("gorev", ""))
            system_prompt = str(data.get("systemPrompt", ""))
            user_prompt = str(data.get("userPrompt", ""))
            lang = str(data.get("lang", "tr")).lower()

            wm = WorkflowManager()
            if not system_prompt and komut:
                system_prompt = wm.get_workflow(komut, gorev, log_action=True, lang=lang)
            if not user_prompt:
                user_prompt = f"Görev: {gorev}" if lang == "tr" else f"Task: {gorev}"

            agent_name, agent_slug = self._resolve_llm_agent(
                wm, komut, str(data.get("agent", "")), str(data.get("agentSlug", ""))
            )

            result = _call_llm_sync(
                provider=provider,
                api_key=api_key,
                model=model,
                base_url=base_url,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                agent_name=agent_name,
                agent_slug=agent_slug,
                komut=komut,
                gorev=gorev,
                lang=lang,
            )

            saved = save_deliverable(
                agent=agent_name,
                agent_slug=agent_slug,
                command=komut or "/mudur",
                task=gorev,
                markdown=result["output"],
                provider=result["provider"],
                model=result["model"],
                usage=result.get("usage"),
                status="draft",
            )
            log_agent_action(
                agent_name,
                komut or "/mudur",
                gorev,
                status="completed",
                deliverable_id=saved["id"],
            )
            result["deliverable_id"] = saved["id"]
            self._send_json(result)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            self._send_json({"error": f"API Error ({exc.code}): {err_body}"}, 500)
        except Exception as exc:
            self._send_json({"error": f"Model Execution Error: {exc}"}, 500)

    def _handle_llm_stream(self) -> None:
        """Real token-by-token SSE streaming endpoint for Gemini, OpenAI, Ollama/Custom, Anthropic & Builtin."""
        try:
            data = self._read_json_body()
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)
            return

        provider = str(data.get("provider", "builtin")).lower()
        api_key = _resolve_api_key(provider, str(data.get("apiKey", "")))
        model = str(data.get("model", "")).strip()
        base_url = str(data.get("baseUrl", "")).strip()
        komut = str(data.get("komut", ""))
        gorev = str(data.get("gorev", ""))
        system_prompt = str(data.get("systemPrompt", ""))
        user_prompt = str(data.get("userPrompt", ""))
        lang = str(data.get("lang", "tr")).lower()

        wm = WorkflowManager()
        if not system_prompt and komut:
            system_prompt = wm.get_workflow(komut, gorev, log_action=True, lang=lang)
        if not user_prompt:
            user_prompt = f"Görev: {gorev}" if lang == "tr" else f"Task: {gorev}"

        agent_name, agent_slug = self._resolve_llm_agent(
            wm, komut, str(data.get("agent", "")), str(data.get("agentSlug", ""))
        )

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "close")
        self.close_connection = True
        self._set_cors_headers()
        self.end_headers()

        def _emit(payload: dict[str, Any]) -> None:
            msg = f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            self.wfile.write(msg.encode("utf-8"))
            self.wfile.flush()

        try:
            for event in _stream_llm_events(
                provider=provider,
                api_key=api_key,
                model=model,
                base_url=base_url,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                agent_name=agent_name,
                agent_slug=agent_slug,
                komut=komut,
                gorev=gorev,
                lang=lang,
            ):
                if event.get("type") == "done":
                    saved = save_deliverable(
                        agent=agent_name,
                        agent_slug=agent_slug,
                        command=komut or "/mudur",
                        task=gorev,
                        markdown=event["output"],
                        provider=event["provider"],
                        model=event["model"],
                        usage=event.get("usage"),
                        status="draft",
                    )
                    log_agent_action(
                        agent_name,
                        komut or "/mudur",
                        gorev,
                        status="completed",
                        deliverable_id=saved["id"],
                    )
                    event["deliverable_id"] = saved["id"]
                _emit(event)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            try:
                _emit({"type": "error", "error": f"API Error ({exc.code}): {err_body}"})
            except OSError:
                pass
        except Exception as exc:
            try:
                _emit({"type": "error", "error": str(exc)})
            except OSError:
                pass

    def _handle_pipeline_stream(self) -> None:
        """Execute a multi-agent pipeline sequentially, streaming each agent's output via SSE."""
        try:
            data = self._read_json_body()
        except Exception as exc:
            self._send_json({"error": str(exc)}, 400)
            return

        raw_pipe = str(data.get("pipeline", data.get("senaryo", ""))).strip()
        pipe_key = resolve_pipeline_key(raw_pipe)
        if not pipe_key:
            self._send_json(
                {
                    "error": f"Unknown pipeline '{raw_pipe}'. Valid options: {', '.join(PIPELINES.keys())}"
                },
                400,
            )
            return

        provider = str(data.get("provider", "builtin")).lower()
        api_key = _resolve_api_key(provider, str(data.get("apiKey", "")))
        model = str(data.get("model", "")).strip()
        base_url = str(data.get("baseUrl", "")).strip()
        gorev = str(data.get("gorev", "")).strip()
        lang = str(data.get("lang", "tr")).lower()

        pipe_info = PIPELINES[pipe_key]
        steps = list(pipe_info["steps"])
        pipe_title = pipe_info["title_en"] if lang == "en" else pipe_info["title_tr"]

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "close")
        self.close_connection = True
        self._set_cors_headers()
        self.end_headers()

        def _emit(payload: dict[str, Any]) -> None:
            msg = f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            self.wfile.write(msg.encode("utf-8"))
            self.wfile.flush()

        wm = WorkflowManager()
        prior_outputs: list[tuple[str, str, str]] = []
        full_sections: list[str] = [f"# {pipe_title}: {gorev or 'Brief'}\n"]
        total_in = 0
        total_out = 0
        total_cost = 0.0
        used_provider = provider
        used_model = model or "local-template-engine"

        try:
            _emit({"type": "delta", "text": full_sections[0]})
            total_steps = len(steps)

            for idx, (cmd, desc_tr, desc_en) in enumerate(steps, start=1):
                agent_name, agent_slug = self._resolve_llm_agent(wm, cmd, "", "")
                step_desc = desc_en if lang == "en" else desc_tr

                ctx_parts = [f"{'Task' if lang == 'en' else 'Görev'}: {gorev or step_desc}"]
                if prior_outputs:
                    prev_summary = []
                    for p_agent, p_cmd, p_out in prior_outputs[-2:]:
                        snippet = p_out.strip()
                        if len(snippet) > 900:
                            snippet = snippet[:900] + "\n..."
                        prev_summary.append(f"### {p_agent} ({p_cmd})\n{snippet}")
                    header_lbl = "Previous Pipeline Outputs" if lang == "en" else "Önceki Pipeline Çıktıları"
                    ctx_parts.append(f"## {header_lbl}\n" + "\n\n".join(prev_summary))
                step_context = "\n\n".join(ctx_parts)

                _emit(
                    {
                        "type": "step_start",
                        "index": idx,
                        "total": total_steps,
                        "agent": agent_name,
                        "agent_slug": agent_slug,
                        "command": cmd,
                        "description": step_desc,
                    }
                )

                section_hdr = f"\n\n---\n\n## [{idx}/{total_steps}] {agent_name} (`{cmd}`)\n\n"
                _emit({"type": "delta", "text": section_hdr})
                full_sections.append(section_hdr)

                system_prompt = wm.get_workflow(cmd, step_context, log_action=True, lang=lang)
                user_prompt = (
                    f"Step {idx}/{total_steps}: {step_desc}\n\n{step_context}"
                    if lang == "en"
                    else f"Adım {idx}/{total_steps}: {step_desc}\n\n{step_context}"
                )

                step_out = ""
                step_usage: dict[str, Any] = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
                for event in _stream_llm_events(
                    provider=provider,
                    api_key=api_key,
                    model=model,
                    base_url=base_url,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    agent_name=agent_name,
                    agent_slug=agent_slug,
                    komut=cmd,
                    gorev=gorev or step_desc,
                    lang=lang,
                ):
                    if event.get("type") == "delta":
                        _emit(event)
                    elif event.get("type") == "done":
                        step_out = str(event.get("output", ""))
                        step_usage = event.get("usage") or step_usage
                        used_provider = str(event.get("provider", used_provider))
                        used_model = str(event.get("model", used_model))

                full_sections.append(step_out)
                prior_outputs.append((agent_name, cmd, step_out))
                total_in += int(step_usage.get("input_tokens", 0) or 0)
                total_out += int(step_usage.get("output_tokens", 0) or 0)
                total_cost += float(step_usage.get("cost_usd", 0.0) or 0.0)

                step_saved = save_deliverable(
                    agent=agent_name,
                    agent_slug=agent_slug,
                    command=cmd,
                    task=gorev or step_desc,
                    markdown=step_out,
                    provider=used_provider,
                    model=used_model,
                    usage=step_usage,
                    status="draft",
                )
                log_agent_action(
                    agent_name,
                    cmd,
                    gorev or step_desc,
                    status="completed",
                    deliverable_id=step_saved["id"],
                )
                _emit(
                    {
                        "type": "step_done",
                        "index": idx,
                        "total": total_steps,
                        "agent": agent_name,
                        "deliverable_id": step_saved["id"],
                        "usage": step_usage,
                    }
                )

            full_markdown = "".join(full_sections)
            total_usage = {
                "input_tokens": total_in,
                "output_tokens": total_out,
                "cost_usd": round(total_cost, 6),
            }
            combined = save_deliverable(
                agent="Müdür",
                agent_slug="mudur",
                command=f"/pipeline {pipe_key}",
                task=gorev or pipe_title,
                markdown=full_markdown,
                provider=used_provider,
                model=used_model,
                usage=total_usage,
                status="draft",
            )
            _emit(
                {
                    "type": "done",
                    "pipeline": pipe_key,
                    "output": full_markdown,
                    "provider": used_provider,
                    "model": used_model,
                    "usage": total_usage,
                    "deliverable_id": combined["id"],
                }
            )
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            safe_err = f"API Error ({exc.code}): {err_body}"
            if api_key:
                safe_err = safe_err.replace(api_key, "***")
            try:
                _emit({"type": "error", "error": safe_err})
            except OSError:
                pass
        except Exception as exc:
            safe_err = str(exc)
            if api_key:
                safe_err = safe_err.replace(api_key, "***")
            try:
                _emit({"type": "error", "error": safe_err})
            except OSError:
                pass

    def _resolve_llm_agent(
        self, wm: WorkflowManager, komut: str, raw_agent: str, raw_slug: str
    ) -> tuple[str, str]:
        """Infer canonical agent name and slug from command when caller omits them."""
        agent_slug = raw_slug.strip()
        agent_name = raw_agent.strip()
        if (not agent_slug or not agent_name) and komut:
            canonical_cmd, _, custom_path = wm.resolve_command_full(komut)
            if custom_path is not None:
                if not agent_slug:
                    agent_slug = custom_path.stem.lower()
                if not agent_name:
                    agent_name = custom_path.stem.replace("-", " ").title()
            elif canonical_cmd:
                if not agent_slug:
                    agent_slug = COMMAND_TO_SLUG.get(canonical_cmd, "")
                if not agent_name:
                    agent_name = COMMAND_TO_AGENT.get(canonical_cmd, "")
        if not agent_name:
            agent_name = resolve_agent_name_from_slug(agent_slug)
        return agent_name, agent_slug

    def _handle_config(self) -> None:
        server_path = str((Path(__file__).resolve().parent.parent / "server.py"))
        server_path_unix = server_path.replace("\\", "/")

        uvx_block = {"mcpServers": {"ada-turbo": {"command": "uvx", "args": ["ada-turbo-ai-mcp"]}}}
        local_block = {"mcpServers": {"ada-turbo": {"command": "python", "args": [server_path_unix]}}}
        vscode_uvx = {
            "servers": {
                "ada-turbo": {"type": "stdio", "command": "uvx", "args": ["ada-turbo-ai-mcp"]}
            }
        }
        vscode_local = {
            "servers": {
                "ada-turbo": {"type": "stdio", "command": "python", "args": [server_path_unix]}
            }
        }

        configs = {
            "absolute_path": server_path,
            "uvx": {
                "antigravity": uvx_block,
                "cursor": uvx_block,
                "claude_desktop": uvx_block,
                "windsurf": uvx_block,
                "vscode": vscode_uvx,
                "claude_code": "claude mcp add ada-turbo -- uvx ada-turbo-ai-mcp",
            },
            "local": {
                "antigravity": local_block,
                "cursor": local_block,
                "claude_desktop": local_block,
                "windsurf": local_block,
                "vscode": vscode_local,
                "claude_code": f'claude mcp add ada-turbo -- python "{server_path_unix}"',
            },
            # Backward-compatible flat keys default to recommended uvx
            "antigravity": uvx_block,
            "claude_desktop": uvx_block,
            "cursor": uvx_block,
            "windsurf": uvx_block,
            "vscode": vscode_uvx,
            "claude_code": "claude mcp add ada-turbo -- uvx ada-turbo-ai-mcp",
        }
        self._send_json(configs)


class RobustThreadingTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = False if sys.platform.startswith("win") else True
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc_type, exc_value, _ = sys.exc_info()
        if exc_type in (ConnectionAbortedError, ConnectionResetError, BrokenPipeError) or (
            exc_value and "10053" in str(exc_value)
        ):
            return
        if not _QUIET_LOGS:
            try:
                super().handle_error(request, client_address)
            except Exception:
                pass


def run_server(
    port: int = 8000,
    auto_port: bool = True,
    host: str = "127.0.0.1",
    quiet: bool = False,
    open_browser: bool = False,
) -> None:
    """Start the hardened Pixel Office Visualizer server."""
    global _QUIET_LOGS
    _QUIET_LOGS = quiet

    _start_status_file_watcher()
    target_port = find_free_port(port, host=host) if auto_port else port

    if not quiet and target_port != port:
        print(
            f"\n⚠️  [INFO] Port {port} busy, switched automatically to port {target_port}.",
            file=sys.stderr,
            flush=True,
        )

    httpd = RobustThreadingTCPServer((host, target_port), OfficeHTTPRequestHandler)
    if open_browser:
        import webbrowser

        display_host = "127.0.0.1" if host == "0.0.0.0" else host
        url = f"http://{display_host}:{target_port}"
        t = threading.Timer(0.6, lambda: webbrowser.open(url))
        t.daemon = True
        t.start()
    if not quiet:
        print("\n=======================================================", file=sys.stderr, flush=True)
        print(f"🚀 ADA Turbo v{__version__} Pixel Office Visualizer Ready!", file=sys.stderr, flush=True)
        print(f"📡 Web UI             : http://{host}:{target_port}", file=sys.stderr, flush=True)
        print(f"⚡ Server-Sent Events : http://{host}:{target_port}/api/events", file=sys.stderr, flush=True)
        print("🛑 Press Ctrl+C to stop", file=sys.stderr, flush=True)
        print("=======================================================\n", file=sys.stderr, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        if not quiet:
            print("\nShutting down server...", file=sys.stderr, flush=True)
        httpd.server_close()


if __name__ == "__main__":
    run_server()
