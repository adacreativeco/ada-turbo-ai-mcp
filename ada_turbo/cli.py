"""Unified CLI entrypoint for ADA Turbo (MCP stdio/HTTP/SSE + Pixel Office Web Visualizer)."""

from __future__ import annotations

import argparse
import os
import sys
import threading

from . import __version__
from .paths import ensure_utf8_stdio, get_assets_root, get_state_dir, load_dotenv_if_present


def run_doctor(port: int = 8000, host: str = "127.0.0.1") -> int:
    """Print an environment and readiness diagnostic summary (never prints API keys)."""
    from .catalog import COMMAND_TO_AGENT, PIPELINES
    from .mcp_server import MCP_SDK_MAJOR
    from .web_server import is_port_in_use
    from .workflow_manager import get_brand_profile, list_custom_agents, list_deliverables

    assets = get_assets_root()
    atlas = assets / "static" / "sprite_atlas.png"
    brand_txt, brand_path = get_brand_profile()
    custom_agents = list_custom_agents()
    deliverables = list_deliverables(limit=100)
    port_busy = is_port_in_use(port, host=host)

    env_flags = {
        "GEMINI": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
        "OPENAI": bool(os.environ.get("OPENAI_API_KEY")),
        "ANTHROPIC": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "ADA_LLM_BASE_URL": bool(os.environ.get("ADA_LLM_BASE_URL")),
    }
    env_summary = ", ".join(f"{k}={'set' if v else 'unset'}" for k, v in env_flags.items())

    print(f"ADA Turbo v{__version__} — Doctor")
    print(f"  Python         : {sys.version.split()[0]} ({sys.executable})")
    print(f"  MCP SDK        : v{MCP_SDK_MAJOR}")
    print(f"  Roles / Pipes  : {len(COMMAND_TO_AGENT)} roles, {len(PIPELINES)} pipelines")
    print(f"  Assets root    : {assets} (atlas={'OK' if atlas.is_file() else 'MISSING'})")
    print(f"  State dir      : {get_state_dir()}")
    print(f"  Brand profile  : {brand_path if brand_txt else 'not configured'}")
    print(f"  Custom agents  : {len(custom_agents)}")
    print(f"  Deliverables   : {len(deliverables)}")
    print(f"  LLM env keys   : {env_summary}")
    print(f"  Port {host}:{port} : {'in use (auto-port will pick next free)' if port_busy else 'free'}")
    return 0 if atlas.is_file() else 1


def main(argv: list[str] | None = None) -> None:
    ensure_utf8_stdio()
    load_dotenv_if_present()

    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0] == "doctor":
        doc_parser = argparse.ArgumentParser(prog="ada-turbo doctor")
        doc_parser.add_argument("--port", "-p", type=int, default=8000)
        doc_parser.add_argument("--host", default="127.0.0.1")
        doc_args = doc_parser.parse_args(raw_args[1:])
        raise SystemExit(run_doctor(port=doc_args.port, host=doc_args.host))

    parser = argparse.ArgumentParser(
        prog="ada-turbo",
        description=f"ADA Turbo v{__version__} — Agency Operating System (MCP Server + Pixel Office Visualizer)",
    )
    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"ada-turbo {__version__}",
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Run environment diagnostics and exit.",
    )
    parser.add_argument(
        "--web",
        "-w",
        action="store_true",
        help="Start only the interactive Pixel Office Web Visualizer (blocking).",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Automatically open the Pixel Office Web UI in your default browser.",
    )
    parser.add_argument(
        "--no-web",
        action="store_true",
        help="Run MCP server only without starting the background Pixel Office web server.",
    )
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=8000,
        help="Port for the Pixel Office web visualizer (default: 8000).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind host for the web/HTTP server (default: 127.0.0.1 for security).",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http", "sse"),
        default="stdio",
        help="MCP transport protocol (default: stdio).",
    )
    parser.add_argument(
        "--mcp-port",
        type=int,
        default=8001,
        help="Port for remote MCP HTTP/SSE transport (default: 8001).",
    )

    args = parser.parse_args(raw_args)

    if args.doctor:
        raise SystemExit(run_doctor(port=args.port, host=args.host))

    if args.web:
        from .web_server import run_server

        run_server(
            port=args.port,
            auto_port=True,
            host=args.host,
            quiet=False,
            open_browser=args.open,
        )
        return

    # Start background Pixel Office visualizer unless --no-web or remote HTTP transport without web
    if not args.no_web and args.transport == "stdio":
        from .web_server import run_server

        web_thread = threading.Thread(
            target=run_server,
            kwargs={
                "port": args.port,
                "auto_port": True,
                "host": args.host,
                "quiet": True,
                "open_browser": args.open,
            },
            daemon=True,
            name="ada-web-bg",
        )
        web_thread.start()

    from .mcp_server import main as run_mcp

    run_mcp(transport=args.transport, host=args.host, port=args.mcp_port)


if __name__ == "__main__":
    main()
