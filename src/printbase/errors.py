"""Exception types raised by the PrintBase SDK."""

from __future__ import annotations


class PrintBaseError(Exception):
    """Base class for all errors raised by the PrintBase SDK."""


class ValidationError(PrintBaseError):
    """Raised for invalid local arguments; no HTTP request is performed."""


class APIError(PrintBaseError):
    """Raised when the API returns a non-2xx response.

    Attributes:
        status_code: HTTP status code of the response.
        code: Machine-readable error code from the API (empty string if absent).
        message: Human-readable error message. If the response body was not
            parseable JSON, this is the raw body truncated to ~512 characters.
    """

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(f"[{status_code}] {code}: {message}" if code else f"[{status_code}] {message}")
        self.status_code = status_code
        self.code = code
        self.message = message


class PrintJobTimeoutError(PrintBaseError):
    """Raised when wait_for_print_job exceeds its deadline."""
