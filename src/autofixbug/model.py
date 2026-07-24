from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Status(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    FIXED = "fixed"
    SKIPPED = "skipped"

    @classmethod
    def from_str(cls, s: str) -> "Status":
        return cls(s)


@dataclass(frozen=True)
class BugRecord:
    id: str                       # "<PREFIX>-<source_id>", e.g. "GH-123"
    source: str                   # adapter name, e.g. "github"
    source_ref: str               # upstream link, e.g. issue url
    title: str
    severity: str                 # "critical" | "high" | "medium" | "low"
    area: str                     # "backend" | "frontend" | "unknown"
    status: Status
    fetched_at: str               # iso8601
    description: str = ""
    steps: str = ""
    expected: str = ""
    actual: str = ""
    fixed_pr: Optional[str] = None
    skip_reason: Optional[str] = None
    attempts: int = 0


def classify_area(text: str, keywords: list[str]) -> str:
    low = (text or "").lower()
    return "frontend" if any(k.lower() in low for k in keywords) else "unknown"
