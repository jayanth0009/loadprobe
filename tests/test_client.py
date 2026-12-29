import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from loadprobe.client import run


class Handler(BaseHTTPRequestHandler):
    status = 200
    seen_ids = set()
    lock = threading.Lock()

    def do_GET(self):
        self.send_response(self.status)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def do_POST(self):
        with self.lock:
            self.seen_ids.add(self.headers.get("X-Event-ID"))
        self.send_response(self.status)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class ClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Handler.status = 200
        Handler.seen_ids = set()

    def test_records_successes(self):
        results, elapsed = run(self.url, workers=2, duration=0.3)
        self.assertGreater(len(results), 0)
        self.assertTrue(all(r.status == 200 for r in results))
        self.assertGreater(elapsed, 0.25)

    def test_records_server_errors(self):
        Handler.status = 500
        results, _ = run(self.url, workers=2, duration=0.3)
        self.assertTrue(all(r.status == 500 for r in results))
        self.assertTrue(all(r.latency_ms >= 0 for r in results))

    def test_sequence_header_is_unique_per_request(self):
        results, _ = run(self.url, method="POST", body=b"{}", workers=2, duration=0.3,
                         sequence_header="X-Event-ID", sequence_prefix="evt-")
        self.assertGreater(len(results), 1)
        self.assertEqual(len(Handler.seen_ids), len(results))
        self.assertTrue(all(str(value).startswith("evt-") for value in Handler.seen_ids))

    def test_no_sequence_header_means_no_header(self):
        run(self.url, method="POST", body=b"{}", workers=1, duration=0.2)
        self.assertEqual(Handler.seen_ids, {None})

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            run(self.url, workers=0, duration=1)
        with self.assertRaises(ValueError):
            run(self.url, workers=1, duration=0)


if __name__ == "__main__":
    unittest.main()
