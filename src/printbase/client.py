"""HTTP client for the PrintBase cloud printing API."""

from __future__ import annotations

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

from .errors import APIError, PrintJobTimeoutError, ValidationError
from .models import Printer, PrintJob

__version__ = "0.1.0"

SERVER_GLOBAL = "https://api.printbase.cloud"
SERVER_CN = "https://cn.api.printbase.cloud"

_USER_AGENT = f"printbase-python/{__version__}"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PrintBase:
    """Client for the PrintBase API.

    Args:
        api_key: Your PrintBase API key.
        server: Base URL of the API server. Defaults to the global endpoint
            (``SERVER_GLOBAL``); use ``SERVER_CN`` for the China endpoint.
        timeout: Per-HTTP-request timeout in seconds (default 30).
    """

    def __init__(self, api_key: str, server: str = SERVER_GLOBAL, timeout: float = 30.0) -> None:
        if not api_key:
            raise ValidationError("api_key is required")
        self.api_key = api_key
        self.server = server.rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ #
    # HTTP plumbing
    # ------------------------------------------------------------------ #

    def _request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None,
                 idempotency_key: Optional[str] = None) -> Any:
        url = self.server + path
        data: Optional[bytes] = None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": _USER_AGENT,
            "Accept": "application/json",
        }
        if idempotency_key is not None:
            if not isinstance(idempotency_key, str) or not re.fullmatch(r"[!-~]{1,128}", idempotency_key):
                raise ValidationError("Invalid idempotency_key")
            headers["Idempotency-Key"] = idempotency_key
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.build_opener(_NoRedirect).open(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raise self._api_error(exc) from None
        if not raw:
            return None
        return json.loads(raw.decode("utf-8"))

    @staticmethod
    def _api_error(exc: urllib.error.HTTPError) -> APIError:
        try:
            raw = exc.read()
        except OSError:
            raw = b""
        text = raw.decode("utf-8", errors="replace")
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError
            code = str(parsed.get("code", ""))
            message = str(parsed.get("message", ""))
        except ValueError:
            code = ""
            message = text[:512]
        return APIError(status_code=exc.code, code=code, message=message)

    @staticmethod
    def _escape(segment: str) -> str:
        return urllib.parse.quote(str(segment), safe="")

    # ------------------------------------------------------------------ #
    # API methods
    # ------------------------------------------------------------------ #

    def list_printers(self) -> List[Printer]:
        """List all printers. GET /v1/printers"""
        data = self._request("GET", "/v1/printers") or []
        return [Printer.from_dict(item) for item in data]

    def list_computers(self) -> List[Dict[str, Any]]:
        """List all computers (as plain dicts). GET /v1/computers"""
        return self._request("GET", "/v1/computers") or []

    def delete_computer(self, computer_id: str) -> None:
        """Delete a computer. DELETE /v1/computers/{id}

        Raises APIError with status_code 409 if the computer is online.
        """
        self._request("DELETE", f"/v1/computers/{self._escape(computer_id)}")

    def create_print_job(
        self,
        printer_code: Optional[int] = None,
        printer_id: Optional[str] = None,
        content_type: Optional[str] = None,
        content: Optional[bytes] = None,
        content_base64: Optional[str] = None,
        content_url: Optional[str] = None,
        copies: Optional[int] = None,
        options: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> PrintJob:
        """Create a print job. POST /v1/print-jobs

        Exactly one of ``printer_code`` / ``printer_id`` is required (prefer
        ``printer_code``), and exactly one of ``content`` (raw bytes,
        base64-encoded by the SDK) / ``content_base64`` / ``content_url``.
        """
        selectors = sum(x is not None for x in (printer_code, printer_id))
        if selectors != 1:
            raise ValidationError("exactly one of printer_code or printer_id is required")
        if content_type not in ("pdf", "raw"):
            raise ValidationError('content_type must be "pdf" or "raw"')
        sources = sum(x is not None for x in (content, content_base64, content_url))
        if sources != 1:
            raise ValidationError(
                "exactly one of content, content_base64 or content_url is required"
            )
        if copies is not None and copies < 1:
            raise ValidationError("copies must be at least 1")

        body: Dict[str, Any] = {"content_type": content_type}
        if printer_code is not None:
            body["printer_code"] = printer_code
        if printer_id is not None:
            body["printer_id"] = printer_id
        if content is not None:
            body["content"] = base64.b64encode(content).decode("ascii")
        elif content_base64 is not None:
            body["content"] = content_base64
        elif content_url is not None:
            body["content_url"] = content_url
        if copies is not None:
            body["copies"] = copies
        if options is not None:
            body["options"] = options

        data = self._request("POST", "/v1/print-jobs", body, idempotency_key)
        return PrintJob.from_dict(data or {})

    def list_print_jobs(self) -> List[PrintJob]:
        """List print jobs. GET /v1/print-jobs"""
        data = self._request("GET", "/v1/print-jobs") or []
        return [PrintJob.from_dict(item) for item in data]

    def get_print_job(self, job_id: str) -> PrintJob:
        """Get a print job by id. GET /v1/print-jobs/{id}"""
        data = self._request("GET", f"/v1/print-jobs/{self._escape(job_id)}")
        return PrintJob.from_dict(data or {})

    def list_print_job_events(self, job_id: str) -> List[Dict[str, Any]]:
        """List events for a print job (as plain dicts). GET /v1/print-jobs/{id}/events"""
        return self._request("GET", f"/v1/print-jobs/{self._escape(job_id)}/events") or []

    def wait_for_print_job(
        self,
        job_id: str,
        timeout: float = 120.0,
        interval: float = 2.0,
    ) -> PrintJob:
        """Poll get_print_job until the job is ``completed`` or ``failed``.

        Polls every ``interval`` seconds for up to ``timeout`` seconds and
        returns the final PrintJob (a failed print is a result, not an
        exception). Raises PrintJobTimeoutError if the deadline is exceeded.
        """
        deadline = time.monotonic() + timeout
        while True:
            job = self.get_print_job(job_id)
            if job.status in ("completed", "failed"):
                return job
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PrintJobTimeoutError(
                    f"print job {job_id} did not finish within {timeout} seconds"
                )
            time.sleep(min(interval, remaining))
