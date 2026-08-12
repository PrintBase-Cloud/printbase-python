"""Typed models returned by the PrintBase API."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Printer:
    """A printer connected to PrintBase via a desktop agent."""

    id: str = ""
    code: int = 0
    computer_id: str = ""
    printer_uid: str = ""
    name: str = ""
    status: str = ""
    capabilities: List[str] = field(default_factory=list)
    created_at: str = ""
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)
    """The raw response dict, including any fields unknown to this SDK version."""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Printer":
        """Build a Printer from an API response dict, ignoring unknown keys."""
        return cls(
            id=data.get("id", ""),
            code=data.get("code", 0),
            computer_id=data.get("computer_id", ""),
            printer_uid=data.get("printer_uid", ""),
            name=data.get("name", ""),
            status=data.get("status", ""),
            capabilities=list(data.get("capabilities") or []),
            created_at=data.get("created_at", ""),
            raw=data,
        )


@dataclass
class PrintJob:
    """A print job submitted to PrintBase."""

    id: str = ""
    organization_id: str = ""
    printer_id: str = ""
    printer_code: int = 0
    status: str = ""
    content_type: str = ""
    content_url: str = ""
    copies: int = 0
    options: Optional[Dict[str, Any]] = None
    created_at: str = ""
    updated_at: str = ""
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)
    """The raw response dict, including any fields unknown to this SDK version."""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PrintJob":
        """Build a PrintJob from an API response dict, ignoring unknown keys."""
        return cls(
            id=data.get("id", ""),
            organization_id=data.get("organization_id", ""),
            printer_id=data.get("printer_id", ""),
            printer_code=data.get("printer_code", 0),
            status=data.get("status", ""),
            content_type=data.get("content_type", ""),
            content_url=data.get("content_url", ""),
            copies=data.get("copies", 0),
            options=data.get("options"),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
            raw=data,
        )
