from __future__ import annotations
from pathlib import Path
from typing import Iterator
import yaml
from .model import BugRecord, Status


def _meta_dict(rec: BugRecord) -> dict:
    return {
        "id": rec.id,
        "source": rec.source,
        "source_ref": rec.source_ref,
        "title": rec.title,
        "severity": rec.severity,
        "area": rec.area,
        "status": rec.status.value,
        "fetched_at": rec.fetched_at,
        "fixed_pr": rec.fixed_pr,
        "skip_reason": rec.skip_reason,
        "attempts": rec.attempts,
    }


def _bug_md(rec: BugRecord) -> str:
    def section(title: str, body: str) -> str:
        body = body.strip()
        return f"## {title}\n{body if body else '(not provided)'}"
    return (
        f"# {rec.id}: {rec.title}\n\n"
        "## Source\n"
        f"- origin: {rec.source}\n"
        f"- url: {rec.source_ref}\n"
        f"- fetched_at: {rec.fetched_at}\n\n"
        f"{section('Description', rec.description)}\n\n"
        f"{section('Steps to reproduce', rec.steps)}\n\n"
        f"{section('Expected', rec.expected)}\n\n"
        f"{section('Actual', rec.actual)}\n"
    )


def write_bug(bug_dir: Path, rec: BugRecord) -> None:
    bug_dir.mkdir(parents=True, exist_ok=True)
    (bug_dir / "bug.md").write_text(_bug_md(rec))
    (bug_dir / "meta.yml").write_text(yaml.safe_dump(_meta_dict(rec), sort_keys=False))


def read_bug(bug_dir: Path) -> BugRecord:
    with (bug_dir / "meta.yml").open() as fh:
        m = yaml.safe_load(fh) or {}
    return BugRecord(
        id=m["id"], source=m.get("source", ""), source_ref=m.get("source_ref", ""),
        title=m.get("title", ""), severity=m.get("severity", "medium"),
        area=m.get("area", "unknown"), status=Status.from_str(m.get("status", "open")),
        fetched_at=m.get("fetched_at", ""), description="",
        fixed_pr=m.get("fixed_pr"), skip_reason=m.get("skip_reason"),
        attempts=int(m.get("attempts", 0) or 0),
    )


def iter_bug_dirs(bugs_dir: Path) -> Iterator[Path]:
    if not bugs_dir.is_dir():
        return
    for p in sorted(bugs_dir.iterdir()):
        if p.is_dir() and (p / "meta.yml").exists():
            yield p
