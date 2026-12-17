import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from tests.deployment.demo_agent.helpers import load

server = load("server")


def fake_run(message: str) -> str:
    return f"echo:{len(message)}"


class TestHandle(unittest.TestCase):
    def test_query_returns_one_output_chunk(self) -> None:
        body = {"class_method": "query", "input": {"message": "hello"}}
        self.assertEqual(server.handle(server.UNARY_PATH, body, fake_run), [{"output": "echo:5"}])

    def test_each_path_accepts_only_its_own_method(self) -> None:
        stream = {"class_method": "stream_query", "input": {"message": "x"}}
        unary = {"class_method": "query", "input": {"message": "x"}}
        with self.assertRaises(server.BadRequest):
            server.handle(server.UNARY_PATH, stream, fake_run)
        with self.assertRaises(server.BadRequest):
            server.handle(server.STREAM_PATH, unary, fake_run)

    def test_message_must_be_a_non_empty_string(self) -> None:
        for payload in ({}, {"message": ""}, {"message": "  "}, {"message": 3}):
            with self.subTest(payload=payload), self.assertRaises(server.BadRequest):
                server.handle(server.UNARY_PATH, {"class_method": "query", "input": payload}, fake_run)

    def test_wrongly_typed_envelope_fields_are_bad_requests_not_errors(self) -> None:
        for body in (
            {"class_method": [], "input": {"message": "x"}},
            {"class_method": {}, "input": {"message": "x"}},
            {"class_method": "query", "input": ["x"]},
            {"class_method": "query", "input": "x"},
            {"class_method": "query"},
        ):
            with self.subTest(body=body), self.assertRaises(server.BadRequest):
                server.handle(server.UNARY_PATH, body, fake_run)


class TestHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        handler = type("TestHandler", (server.Handler,), {"run": staticmethod(fake_run)})
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def post(self, path: str, data: bytes) -> tuple[int, str]:
        request = urllib.request.Request(self.base + path, data=data, method="POST")
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode()

    def test_health_probe(self) -> None:
        with urllib.request.urlopen(self.base + "/") as response:
            self.assertEqual(response.status, 200)

    def test_unary_round_trip(self) -> None:
        body = json.dumps({"class_method": "query", "input": {"message": "abc"}}).encode()
        self.assertEqual(self.post(server.UNARY_PATH, body), (200, '{"output": "echo:3"}'))

    def test_stream_is_newline_delimited_json(self) -> None:
        body = json.dumps({"class_method": "stream_query", "input": {"message": "abc"}}).encode()
        status, text = self.post(server.STREAM_PATH, body)
        self.assertEqual((status, text), (200, '{"output": "echo:3"}\n'))

    def test_bad_requests_get_400(self) -> None:
        big = json.dumps({"class_method": "query", "input": {"message": "x" * 30_000}}).encode()
        for path, data in ((server.UNARY_PATH, b"not json"), (server.UNARY_PATH, big), ("/nope", b"{}")):
            with self.subTest(path=path):
                self.assertEqual(self.post(path, data)[0], 400)

    def test_runtime_failure_is_a_500_and_neither_response_nor_log_holds_the_message(self) -> None:
        secret = "SECRET-DOCUMENT-TEXT"

        def failing(message: str) -> str:
            raise ValueError(message)  # a ValueError from the agent must not become a 400

        handler = type("FailingHandler", (server.Handler,), {"run": staticmethod(failing)})
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{httpd.server_address[1]}{server.UNARY_PATH}",
                data=json.dumps({"class_method": "query", "input": {"message": secret}}).encode(),
                method="POST",
            )
            with (
                self.assertLogs("demo_agent", level="DEBUG") as logs,
                self.assertRaises(urllib.error.HTTPError) as ctx,
            ):
                urllib.request.urlopen(request)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(ctx.exception.code, 500)
        self.assertNotIn(secret, ctx.exception.read().decode())
        self.assertNotIn(secret, "\n".join(logs.output))
        self.assertEqual(logs.records[0].exc_info, None)
