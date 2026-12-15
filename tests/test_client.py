"""Tests for the PrintBase client against a real local HTTP server."""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, List, Tuple

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from printbase import (  # noqa: E402
    APIError,
    PrintBase,
    PrintJobTimeoutError,
    ValidationError,
)


class RecordedRequest:
    def __init__(self, method: str, path: str, headers: Dict[str, str], body: bytes) -> None:
        self.method = method
        self.path = path
        self.headers = headers
        self.body = body

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8"))


class MockServer:
    """Local HTTP server that records requests and serves scripted responses."""

    def __init__(self) -> None:
        self.requests: List[RecordedRequest] = []
        # queue of (status, body_dict_or_str); when empty, default 200 {} is served
        self.responses: List[Tuple[int, Any]] = []
        self.default_response: Tuple[int, Any] = (200, {})

        mock = self

        class Handler(BaseHTTPRequestHandler):
            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                mock.requests.append(
                    RecordedRequest(self.command, self.path, dict(self.headers), body)
                )
                status, payload = (
                    mock.responses.pop(0) if mock.responses else mock.default_response
                )
                data = (
                    payload.encode("utf-8")
                    if isinstance(payload, str)
                    else json.dumps(payload).encode("utf-8")
                )
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_DELETE = _handle

            def log_message(self, fmt: str, *args: Any) -> None:  # silence
                pass

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()


class ClientTestCase(unittest.TestCase):
    server: MockServer

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = MockServer()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.stop()

    def setUp(self) -> None:
        self.server.requests.clear()
        self.server.responses.clear()
        self.server.default_response = (200, {})
        self.client = PrintBase("test-key", server=self.server.url + "/", timeout=5.0)


class TestAuthHeaders(ClientTestCase):
    def test_bearer_auth_and_user_agent_sent(self) -> None:
        self.server.responses.append((200, []))
        self.client.list_printers()
        self.assertEqual(len(self.server.requests), 1)
        req = self.server.requests[0]
        self.assertEqual(req.method, "GET")
        self.assertEqual(req.path, "/v1/printers")
        self.assertEqual(req.headers.get("Authorization"), "Bearer test-key")
        self.assertEqual(req.headers.get("User-Agent"), "printbase-python/0.1.0")


class TestCreatePrintJob(ClientTestCase):
    def test_bytes_are_base64_encoded_and_unset_fields_omitted(self) -> None:
        zpl = b"^XA^FDhello^FS^XZ"
        self.server.responses.append((200, {"id": "job_1", "status": "queued"}))
        job = self.client.create_print_job(
            printer_code=42, content_type="raw", content=zpl, idempotency_key="label-42"
        )
        req = self.server.requests[0]
        self.assertEqual(req.headers.get("Idempotency-Key"), "label-42")
        self.assertEqual(req.method, "POST")
        self.assertEqual(req.path, "/v1/print-jobs")
        self.assertEqual(req.headers.get("Content-Type"), "application/json")
        body = req.json()
        self.assertEqual(
            body,
            {
                "content_type": "raw",
                "printer_code": 42,
                "content": base64.b64encode(zpl).decode("ascii"),
            },
        )
        # unset fields (printer_id, content_url, copies, options) must be absent
        self.assertNotIn("printer_id", body)
        self.assertNotIn("content_url", body)
        self.assertNotIn("copies", body)
        self.assertNotIn("options", body)
        self.assertEqual(job.id, "job_1")
        self.assertEqual(job.status, "queued")

    def test_content_base64_and_url_pass_through(self) -> None:
        self.server.responses.append((200, {"id": "j1"}))
        self.client.create_print_job(
            printer_id="prn_1", content_type="pdf", content_base64="QUJD", copies=2
        )
        body = self.server.requests[0].json()
        self.assertEqual(body["content"], "QUJD")
        self.assertEqual(body["printer_id"], "prn_1")
        self.assertEqual(body["copies"], 2)

        self.server.responses.append((200, {"id": "j2"}))
        self.client.create_print_job(
            printer_code=7, content_type="pdf", content_url="https://x.example/a.pdf"
        )
        body = self.server.requests[1].json()
        self.assertEqual(body["content_url"], "https://x.example/a.pdf")
        self.assertNotIn("content", body)

    def test_validation_zero_or_two_printer_selectors(self) -> None:
        with self.assertRaises(ValidationError):
            self.client.create_print_job(content_type="pdf", content=b"x")
        with self.assertRaises(ValidationError):
            self.client.create_print_job(
                printer_code=1, printer_id="p", content_type="pdf", content=b"x"
            )
        self.assertEqual(self.server.requests, [])  # no HTTP performed

    def test_validation_zero_or_two_content_sources(self) -> None:
        with self.assertRaises(ValidationError):
            self.client.create_print_job(printer_code=1, content_type="pdf")
        with self.assertRaises(ValidationError):
            self.client.create_print_job(
                printer_code=1,
                content_type="pdf",
                content=b"x",
                content_url="https://x.example/a.pdf",
            )
        self.assertEqual(self.server.requests, [])  # no HTTP performed


class TestAPIError(ClientTestCase):
    def test_401_error_body_is_parsed(self) -> None:
        self.server.responses.append(
            (401, {"code": "UNAUTHORIZED", "message": "bad key"})
        )
        with self.assertRaises(APIError) as ctx:
            self.client.list_printers()
        err = ctx.exception
        self.assertEqual(err.status_code, 401)
        self.assertEqual(err.code, "UNAUTHORIZED")
        self.assertEqual(err.message, "bad key")

    def test_non_json_body_falls_back_to_raw_text(self) -> None:
        self.server.responses.append((502, "<html>Bad Gateway</html>"))
        with self.assertRaises(APIError) as ctx:
            self.client.list_printers()
        err = ctx.exception
        self.assertEqual(err.status_code, 502)
        self.assertEqual(err.code, "")
        self.assertEqual(err.message, "<html>Bad Gateway</html>")


class TestWaitForPrintJob(ClientTestCase):
    def test_polls_until_completed(self) -> None:
        self.server.responses.extend(
            [
                (200, {"id": "job_1", "status": "queued"}),
                (200, {"id": "job_1", "status": "printing"}),
                (200, {"id": "job_1", "status": "completed"}),
            ]
        )
        job = self.client.wait_for_print_job("job_1", timeout=5.0, interval=0.01)
        self.assertEqual(job.status, "completed")
        self.assertEqual(len(self.server.requests), 3)
        for req in self.server.requests:
            self.assertEqual(req.path, "/v1/print-jobs/job_1")

    def test_failed_is_returned_not_raised(self) -> None:
        self.server.responses.append((200, {"id": "job_1", "status": "failed"}))
        job = self.client.wait_for_print_job("job_1", timeout=5.0, interval=0.01)
        self.assertEqual(job.status, "failed")

    def test_timeout_raises(self) -> None:
        self.server.default_response = (200, {"id": "job_1", "status": "queued"})
        with self.assertRaises(PrintJobTimeoutError):
            self.client.wait_for_print_job("job_1", timeout=0.2, interval=0.05)
        self.assertGreaterEqual(len(self.server.requests), 2)


class TestMisc(ClientTestCase):
    def test_path_parameters_are_escaped(self) -> None:
        self.server.responses.append((200, {"id": "a/b"}))
        self.client.get_print_job("a/b c")
        self.assertEqual(self.server.requests[0].path, "/v1/print-jobs/a%2Fb%20c")

    def test_trailing_slash_trimmed_and_unknown_fields_kept_in_raw(self) -> None:
        self.server.responses.append(
            (200, [{"id": "p1", "code": 5, "name": "Zebra", "future_field": 1}])
        )
        printers = self.client.list_printers()
        self.assertEqual(self.server.requests[0].path, "/v1/printers")  # no "//"
        self.assertEqual(printers[0].code, 5)
        self.assertEqual(printers[0].raw["future_field"], 1)

    def test_delete_computer_and_events_paths(self) -> None:
        self.server.responses.append((200, {}))
        self.client.delete_computer("comp_1")
        self.assertEqual(self.server.requests[0].method, "DELETE")
        self.assertEqual(self.server.requests[0].path, "/v1/computers/comp_1")

        self.server.responses.append((200, [{"type": "dispatched"}]))
        events = self.client.list_print_job_events("job_9")
        self.assertEqual(self.server.requests[1].path, "/v1/print-jobs/job_9/events")
        self.assertEqual(events, [{"type": "dispatched"}])


if __name__ == "__main__":
    unittest.main()
