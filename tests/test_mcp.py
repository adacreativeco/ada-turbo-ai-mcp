import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from ada_turbo import __version__
from ada_turbo import mcp_server as mcp_mod
from ada_turbo.web_server import OfficeHTTPRequestHandler, RobustThreadingTCPServer, find_free_port
from ada_turbo.workflow_manager import (
    WorkflowManager,
    delete_custom_agent,
    delete_deliverable,
    get_brand_profile,
    get_custom_agent,
    get_deliverable,
    list_deliverables,
    log_agent_action,
    register_action_listener,
    save_custom_agent,
    save_deliverable,
    set_brand_profile,
    unregister_action_listener,
    update_deliverable_status,
)


class TestWorkflowAndMCP(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_state = os.environ.get("ADA_TURBO_STATE_DIR")
        os.environ["ADA_TURBO_STATE_DIR"] = self._tmp.name
        self.manager = WorkflowManager()

    def tearDown(self):
        if self._old_state is None:
            os.environ.pop("ADA_TURBO_STATE_DIR", None)
        else:
            os.environ["ADA_TURBO_STATE_DIR"] = self._old_state
        self._tmp.cleanup()

    def test_resolve_command_and_aliases(self):
        self.assertEqual(self.manager.resolve_command("/copy"), "yaratici-ekip")
        self.assertEqual(self.manager.resolve_command("/cfo"), "analitik-urun-teknik")
        self.assertEqual(self.manager.resolve_command("  /COPY tagline  "), "yaratici-ekip")
        # English aliases
        self.assertEqual(self.manager.resolve_command("/strategy brief"), "strateji-marka")
        self.assertEqual(self.manager.resolve_command("/brand naming"), "strateji-marka")
        self.assertEqual(self.manager.resolve_command("/seo"), "pazarlama-buyume")
        self.assertEqual(self.manager.resolve_command("/crisis"), "musteri-operasyon")
        self.assertEqual(self.manager.resolve_command("/manager"), "analitik-urun-teknik")
        # Unknown slash command
        self.assertIsNone(self.manager.resolve_command("/gecersiz-komut"))

    def test_free_text_intent_resolution(self):
        cmd, slug, _ = self.manager.resolve_command_full("analyze SaaS runway and burn rate")
        self.assertEqual(cmd, "/cfo")
        self.assertEqual(slug, "analitik-urun-teknik")

        cmd2, slug2, _ = self.manager.resolve_command_full("yeni ürün için tagline ve slogan yaz")
        self.assertEqual(cmd2, "/copy")
        self.assertEqual(slug2, "yaratici-ekip")

        cmd3, slug3, _ = self.manager.resolve_command_full("müşteri churn analizi ve nps raporu yaz")
        self.assertEqual(cmd3, "/cs")
        self.assertEqual(slug3, "musteri-operasyon")

    def test_section_slicing_reduces_tokens(self):
        full = self.manager.load_reference("yaratici-ekip", lang="tr")
        sliced = self.manager.load_agent_section("yaratici-ekip", "/copy", lang="tr")
        self.assertIn("Copywriter", sliced)
        self.assertNotIn("## Art Director", sliced)
        self.assertLess(len(sliced), len(full) * 0.5)

    def test_load_reference_success_and_failure(self):
        content = self.manager.load_reference("strateji-marka")
        self.assertNotIn("[HATA]", content)
        self.assertIn("Strateji & Marka", content)
        bad = self.manager.load_reference("olmayan-dosya")
        self.assertTrue(bad.startswith("[HATA]"))

    def test_get_workflow_tr_and_en(self):
        wf_tr = self.manager.get_workflow("/copy tagline", "Lansman kampanyası")
        self.assertIn("Lansman kampanyası", wf_tr)
        self.assertIn("TEMEL DAVRANIŞ KURALLARI", wf_tr)

        wf_en = self.manager.get_workflow("/strategy brief", "Launch campaign", lang="en")
        self.assertIn("Launch campaign", wf_en)
        self.assertIn("CORE BEHAVIOR RULES", wf_en)
        self.assertIn("Strategy Director", wf_en)

    def test_generate_output_english_and_demo_banner(self):
        output = self.manager.generate_agent_output("cfo", "CFO", "/cfo mrr", "Launch", lang="en")
        self.assertIn("CFO MRR Movement & Revenue Analysis", output)
        self.assertIn("DEMO / OFFLINE TEMPLATE", output)

    def test_brand_profile_injection(self):
        set_brand_profile("Brand: NovaPay\nAudience: EU CFOs", scope="global")
        text, path = get_brand_profile()
        self.assertIn("NovaPay", text)
        self.assertIsNotNone(path)
        wf = self.manager.get_workflow("/copy tagline", "Summer launch", log_action=False)
        self.assertIn("NovaPay", wf)

    def test_custom_user_agent_discovery(self):
        agents_dir = Path(self._tmp.name) / "agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        (agents_dir / "hukuk.md").write_text("# Hukuk Danışmanı\nKVKK uyumluluk kontrol listesi.\n", encoding="utf-8")
        wf = self.manager.get_workflow("/hukuk", "Sözleşme inceleme", log_action=False)
        self.assertIn("KVKK uyumluluk kontrol listesi", wf)

    def test_pipeline_orchestration(self):
        res = self.manager.get_pipeline_workflow("launch", "NovaPay v2", lang="en", log_action=True)
        self.assertNotIn("error", res)
        self.assertEqual(res["pipeline"], "lansman")
        self.assertGreaterEqual(len(res["steps"]), 4)
        self.assertIn("NovaPay v2", res["workflow"])

    def test_deliverable_lifecycle(self):
        saved = save_deliverable(
            agent="CFO",
            command="/cfo runway",
            task="Q3 check",
            markdown="# Runway Report\n\nAll good.",
        )
        self.assertEqual(saved["status"], "draft")
        fetched = get_deliverable(saved["id"])
        self.assertIsNotNone(fetched)
        self.assertIn("Runway Report", fetched["markdown"])

        updated = update_deliverable_status(saved["id"], "approved")
        self.assertEqual(updated["status"], "approved")
        items = list_deliverables(status="approved")
        self.assertEqual(len(items), 1)

        self.assertTrue(delete_deliverable(saved["id"]))
        self.assertIsNone(get_deliverable(saved["id"]))
        self.assertFalse(delete_deliverable(saved["id"]))

    def test_custom_agent_crud_and_validation(self):
        saved = save_custom_agent("legal-helper", "# Legal Helper\nReview NDA clauses.", scope="global")
        self.assertEqual(saved["command"], "/legal-helper")
        fetched = get_custom_agent("legal-helper")
        self.assertIsNotNone(fetched)
        self.assertIn("Review NDA", fetched["content"])
        with self.assertRaises(ValueError):
            save_custom_agent("../evil", "# Bad", scope="global")
        self.assertTrue(delete_custom_agent("legal-helper"))
        self.assertIsNone(get_custom_agent("legal-helper"))

    def test_mcp_app_dark_studio_html(self):
        html_out = mcp_mod.pixel_office_mcp_app()
        self.assertIn(f"v{__version__}", html_out)
        self.assertIn("#0c0e13", html_out)
        self.assertIn("#f59e0b", html_out)
        self.assertIn("getadaai.com", html_out)
        self.assertNotIn("<script src=", html_out)
        self.assertNotIn("https://fonts.googleapis.com", html_out)

    def test_action_listener_lifecycle(self):
        received = []
        def listener(evt):
            received.append(evt)
        register_action_listener(listener)
        try:
            log_agent_action("Test Ajanı", "/test", "Test Görevi", status="started")
            log_agent_action("Test Ajanı", "/test", "Test Görevi", status="completed")
            self.assertEqual(len(received), 2)
            self.assertEqual(received[0]["status"], "started")
            self.assertEqual(received[1]["status"], "completed")
        finally:
            unregister_action_listener(listener)

    def test_mcp_server_registrations(self):
        tools = asyncio.run(mcp_mod.mcp.list_tools())
        tool_names = {t.name for t in tools}
        for expected in (
            "ada_workflow",
            "ada_pipeline",
            "ada_komutlar",
            "ada_kurallar",
            "ada_marka_profili",
            "ada_gecmis",
            "ada_deliverables",
            "ada_cfo_hesapla",
            "ada_seo_denetle",
            "ada_marka_domain_kontrol",
            "ada_ofis",
        ):
            self.assertIn(expected, tool_names)

        resources = asyncio.run(mcp_mod.mcp.list_resources())
        uris = {str(r.uri) for r in resources}
        self.assertIn("ui://ada-turbo/pixel-office.html", uris)
        self.assertIn("ada://status", uris)

        prompts = asyncio.run(mcp_mod.mcp.list_prompts())
        self.assertGreaterEqual(len(prompts), 13)

    def test_live_web_server_endpoints(self):
        port = find_free_port(8950, max_tries=50)
        httpd = RobustThreadingTCPServer(("127.0.0.1", port), OfficeHTTPRequestHandler)
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        time.sleep(0.1)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=5) as res:
                self.assertEqual(res.status, 200)
                st = json.loads(res.read().decode("utf-8"))
                self.assertIn("history", st)
                self.assertEqual(st.get("version"), __version__)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config", timeout=5) as res:
                cfg = json.loads(res.read().decode("utf-8"))
                self.assertIn("uvx", cfg)
                self.assertIn("local", cfg)
                self.assertIn("windsurf", cfg["uvx"])
                self.assertIn("vscode", cfg["uvx"])

            # POST /api/llm-test (builtin ok, missing openai key -> 400)
            req_test = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/llm-test",
                data=json.dumps({"provider": "builtin"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_test, timeout=5) as res:
                td = json.loads(res.read().decode("utf-8"))
                self.assertTrue(td["ok"])
                self.assertEqual(td["provider"], "builtin")

            req_missing = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/llm-test",
                data=json.dumps({"provider": "openai", "apiKey": ""}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            old_oa = os.environ.pop("OPENAI_API_KEY", None)
            try:
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req_missing, timeout=5)
                self.assertEqual(ctx.exception.code, 400)
            finally:
                if old_oa is not None:
                    os.environ["OPENAI_API_KEY"] = old_oa

            # DELETE /api/deliverables/<id>
            req_create = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/deliverables",
                data=json.dumps({"agent": "CFO", "command": "/cfo", "task": "Del test", "markdown": "# Test"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_create, timeout=5) as res:
                created = json.loads(res.read().decode("utf-8"))
            req_del = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/deliverables/{created['id']}",
                method="DELETE",
            )
            with urllib.request.urlopen(req_del, timeout=5) as res:
                self.assertTrue(json.loads(res.read().decode("utf-8"))["deleted"])
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/deliverables/{created['id']}", timeout=5)
            self.assertEqual(ctx.exception.code, 404)

            # POST / GET / DELETE /api/custom-agents
            req_ca = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/custom-agents",
                data=json.dumps({"slug": "qa-bot", "content": "# QA Bot\nCheck regressions.", "scope": "global"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_ca, timeout=5) as res:
                self.assertEqual(res.status, 201)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/custom-agents/qa-bot", timeout=5) as res:
                self.assertIn("Check regressions", json.loads(res.read().decode("utf-8"))["content"])
            req_ca_del = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/custom-agents/qa-bot",
                method="DELETE",
            )
            with urllib.request.urlopen(req_ca_del, timeout=5) as res:
                self.assertTrue(json.loads(res.read().decode("utf-8"))["deleted"])

            # Invalid custom-agent slug traversal rejected
            req_ca_bad = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/custom-agents",
                data=json.dumps({"slug": "../evil", "content": "# Bad", "scope": "global"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req_ca_bad, timeout=5)
            self.assertEqual(ctx.exception.code, 400)

            # Live chained multi-agent pipeline streaming (POST /api/pipeline-stream)
            req_pipe = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/pipeline-stream",
                data=json.dumps({
                    "pipeline": "kriz",
                    "gorev": "API outage communication",
                    "provider": "builtin",
                    "lang": "en",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_pipe, timeout=15) as res:
                self.assertEqual(res.status, 200)
                pipe_events = []
                for line in res.read().decode("utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("data:"):
                        pipe_events.append(json.loads(line[5:].strip()))
                starts = [e for e in pipe_events if e.get("type") == "step_start"]
                dones = [e for e in pipe_events if e.get("type") == "step_done"]
                final = [e for e in pipe_events if e.get("type") == "done"]
                self.assertEqual(len(starts), 4)
                self.assertEqual(len(dones), 4)
                self.assertEqual(len(final), 1)
                self.assertEqual(final[0]["pipeline"], "kriz")
                self.assertTrue(bool(final[0].get("deliverable_id")))
                self.assertIn("Crisis", final[0]["output"])

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/pipelines?lang=en", timeout=5) as res:
                pipes = json.loads(res.read().decode("utf-8"))
                self.assertGreaterEqual(len(pipes), 5)

            req_data = json.dumps({
                "provider": "builtin",
                "komut": "/copy tagline",
                "gorev": "Test SaaS fintech lansmanı",
                "lang": "tr",
            }).encode("utf-8")
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/llm-stream",
                data=req_data,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=5) as res:
                self.assertEqual(res.status, 200)
                body = res.read().decode("utf-8")
                self.assertIn('"type": "delta"', body)
                self.assertIn('"type": "done"', body)

            # Regression: Playground omits agentSlug -> backend must infer Strateji Direktörü, not generic Ajan!
            req_pg = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/llm-stream",
                data=json.dumps({
                    "provider": "builtin",
                    "komut": "/strateji yaratici-brief",
                    "gorev": "NovaPay launch",
                    "lang": "en",
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_pg, timeout=5) as res:
                self.assertEqual(res.status, 200)
                pg_body = res.read().decode("utf-8")
                self.assertIn("Creative Brief: NovaPay launch", pg_body)
                self.assertNotIn("Ajan Raporu", pg_body)

            # Regression: /favicon.ico returns 204 instead of 403
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/favicon.ico", timeout=5) as res:
                self.assertEqual(res.status, 204)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_cli_version_and_doctor(self):
        env = {**os.environ, "ADA_TURBO_STATE_DIR": self._tmp.name}
        ver = subprocess.run(
            [sys.executable, "-m", "ada_turbo.cli", "--version"],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        self.assertEqual(ver.returncode, 0, ver.stderr)
        self.assertIn(__version__, ver.stdout)

        doc = subprocess.run(
            [sys.executable, "-m", "ada_turbo.cli", "doctor"],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        self.assertEqual(doc.returncode, 0, doc.stderr)
        self.assertIn("Doctor", doc.stdout)
        self.assertIn("atlas=OK", doc.stdout)
        self.assertIn("26 roles", doc.stdout)

    def test_mcp_stdio_jsonrpc_e2e(self):
        """Real subprocess MCP stdio handshake: initialize -> tools/list -> tools/call -> resources/read."""
        env = {**os.environ, "ADA_TURBO_STATE_DIR": self._tmp.name, "PYTHONUNBUFFERED": "1"}
        proc = subprocess.Popen(
            [sys.executable, "-m", "ada_turbo.cli", "--no-web"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        try:
            def _send(msg):
                assert proc.stdin is not None
                proc.stdin.write(json.dumps(msg) + "\n")
                proc.stdin.flush()

            def _recv():
                assert proc.stdout is not None
                line = proc.stdout.readline()
                self.assertTrue(bool(line), "Unexpected EOF from MCP stdio server")
                return json.loads(line)

            _send({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "ada-e2e-test", "version": "1.0.0"},
                },
            })
            init_resp = _recv()
            self.assertEqual(init_resp.get("id"), 1)
            self.assertIn("result", init_resp)

            _send({"jsonrpc": "2.0", "method": "notifications/initialized"})

            _send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            tools_resp = _recv()
            self.assertEqual(tools_resp.get("id"), 2)
            t_names = {t["name"] for t in tools_resp["result"]["tools"]}
            self.assertIn("ada_cfo_hesapla", t_names)
            self.assertIn("ada_ofis", t_names)

            _send({
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "ada_cfo_hesapla",
                    "arguments": {
                        "mode": "runway",
                        "veri_json": json.dumps({
                            "cash_balance": 1200000,
                            "monthly_revenue": 100000,
                            "monthly_expenses": 200000,
                        }),
                    },
                },
            })
            call_resp = _recv()
            self.assertEqual(call_resp.get("id"), 3)
            self.assertIn("12.0", json.dumps(call_resp["result"]))

            _send({
                "jsonrpc": "2.0",
                "id": 4,
                "method": "resources/read",
                "params": {"uri": "ui://ada-turbo/pixel-office.html"},
            })
            res_resp = _recv()
            self.assertEqual(res_resp.get("id"), 4)
            contents = res_resp["result"]["contents"]
            self.assertIn(f"v{__version__}", contents[0]["text"])
        finally:
            if proc.stdin:
                proc.stdin.close()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
