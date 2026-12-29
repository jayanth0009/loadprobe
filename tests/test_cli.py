import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from loadprobe.cli import main


class Handler(BaseHTTPRequestHandler):
    status = 200

    def do_GET(self):
        self.send_response(self.status)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class CliTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Handler.status = 200

    def test_clean_run_exits_zero(self):
        self.assertEqual(main(["--url", self.url, "--duration", "0.3", "--workers", "1"]), 0)

    def test_errors_fail_the_run(self):
        Handler.status = 500
        code = main(["--url", self.url, "--duration", "0.3", "--workers", "1", "--format", "json"])
        self.assertEqual(code, 1)

    def test_allowed_error_rate(self):
        Handler.status = 500
        code = main(["--url", self.url, "--duration", "0.3", "--workers", "1",
                     "--max-error-rate", "100"])
        self.assertEqual(code, 0)

    def test_json_output(self):
        import contextlib
        import io
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            main(["--url", self.url, "--duration", "0.3", "--workers", "1", "--format", "json"])
        payload = json.loads(buffer.getvalue())
        self.assertIn("p95_ms", payload)
        self.assertGreater(payload["requests"], 0)

    def test_html_report_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.html"
            import contextlib
            import io
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["--url", self.url, "--duration", "0.3", "--workers", "1",
                             "--format", "html", "--out", str(out)])
            self.assertEqual(code, 0)
            page = out.read_text()
        self.assertIn("Load test report", page)
        self.assertIn("Latency distribution", page)
        self.assertIn("Requests per second", page)

    def test_bad_header_format(self):
        with self.assertRaises(SystemExit):
            main(["--url", self.url, "--header", "nonsense"])


if __name__ == "__main__":
    unittest.main()
