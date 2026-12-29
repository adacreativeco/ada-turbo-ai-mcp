import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from ada_turbo.tools_engine import _SafeRedirectHandler, validate_public_url
from ada_turbo.web_server import OfficeHTTPRequestHandler, RobustThreadingTCPServer, find_free_port
from ada_turbo.workflow_manager import WorkflowManager


class TestSecurity(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_state = os.environ.get("ADA_TURBO_STATE_DIR")
        os.environ["ADA_TURBO_STATE_DIR"] = self._tmp.name
        self.port = find_free_port(8970, max_tries=50)
        self.httpd = RobustThreadingTCPServer(("127.0.0.1", self.port), OfficeHTTPRequestHandler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        time.sleep(0.1)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        if self._old_state is None:
            os.environ.pop("ADA_TURBO_STATE_DIR", None)
        else:
            os.environ["ADA_TURBO_STATE_DIR"] = self._old_state
        self._tmp.cleanup()

    def test_reference_path_traversal_blocked(self):
        wm = WorkflowManager()
        for bad in ("../pyproject.toml", "../../etc/passwd", "a/b", "..\\server.py", "unknown"):
            res = wm.load_reference(bad)
            self.assertTrue(res.startswith("[HATA]"), f"Expected block for {bad}, got: {res[:50]}")

    def test_static_allowlist_blocks_sensitive_files(self):
        for path in ("/.git/HEAD", "/pyproject.toml", "/server.py", "/ada_turbo/web_server.py", "/agent_status.json", "/../README.md"):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as res:
                    self.fail(f"Expected 403 for {path}, got {res.status}")
            except urllib.error.HTTPError as exc:
                self.assertEqual(exc.code, 403, f"Expected 403 for {path}, got {exc.code}")

    def test_static_allowlist_serves_index_and_atlas(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as res:
            self.assertEqual(res.status, 200)
            self.assertIn(b"ADA Turbo", res.read())

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/static/sprite_atlas.png", timeout=5) as res:
            self.assertEqual(res.status, 200)
            self.assertEqual(res.headers.get("Content-Type"), "image/png")

    def test_cors_restricts_evil_origin(self):
        evil_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/status",
            headers={"Origin": "https://evil.example.com"},
        )
        with urllib.request.urlopen(evil_req, timeout=5) as res:
            self.assertIsNone(res.headers.get("Access-Control-Allow-Origin"))

        ok_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/status",
            headers={"Origin": "http://localhost:8000"},
        )
        with urllib.request.urlopen(ok_req, timeout=5) as res:
            self.assertEqual(res.headers.get("Access-Control-Allow-Origin"), "http://localhost:8000")

    def test_ssrf_url_validation(self):
        for bad_url in (
            "http://127.0.0.1:8000/api/status",
            "http://localhost/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.1/",
            "http://192.168.1.1/",
            "file:///etc/passwd",
        ):
            ok, _ = validate_public_url(bad_url)
            self.assertFalse(ok, f"Expected SSRF block for {bad_url}")

    def test_ssrf_redirect_guard_blocks_internal_targets(self):
        handler = _SafeRedirectHandler(max_redirects=2)
        req = urllib.request.Request("https://example.com/start")
        for target in (
            "http://127.0.0.1:8000/api/status",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost/admin",
            "file:///etc/passwd",
        ):
            with self.assertRaises(urllib.error.URLError, msg=f"Expected redirect block for {target}"):
                handler.redirect_request(req, None, 302, "Found", {}, target)

    def test_frontend_xss_escaping_present(self):
        js = (Path(__file__).parent.parent / "static" / "js" / "api.js").read_text(encoding="utf-8")
        self.assertIn("function escapeHtml(", js)
        self.assertIn("formatInlineSafe(", js)


if __name__ == "__main__":
    unittest.main()
