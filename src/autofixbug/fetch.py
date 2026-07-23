from __future__ import annotations
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .adapters import base as _base  # noqa: F401  (ensure adapters registered)
from .adapters.base import AdapterCtx, resolve_adapter
from .config import Config
from .io import read_bug, write_bug
from .model import BugRecord, Status


def _default_run_gh(args: list[str]) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"gh failed: {proc.stderr.strip() or proc.returncode}")
    return proc.stdout


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_bugs(root: Path, config: Config, source_filter: str | None = None,
               run_gh=None) -> dict:
    run_gh = run_gh or _default_run_gh
    bugs_dir = root / "bugs"
    bugs_dir.mkdir(parents=True, exist_ok=True)
    summary = {"new": 0, "refreshed": 0, "preserved": 0, "errors": [], "all_failed": 0}
    attempted = 0

    for src in config.sources:
        if source_filter and src.get("name") != source_filter:
            continue
        if not src.get("enabled", True):
            continue
        attempted += 1  # this source is enabled + not filtered — counts as attempted
        adapter = resolve_adapter(src.get("adapter", ""))
        if adapter is None:
            summary["errors"].append(f"unknown adapter: {src.get('adapter')}")
            continue
        ctx = AdapterCtx(config, run_gh)
        try:
            records = adapter.fetch(ctx)
        except Exception as e:  # one source failing must not abort the others
            summary["errors"].append(f"{src.get('name')}: {e}")
            continue

        for rec in records:
            bug_dir = bugs_dir / rec.id
            if (bug_dir / "meta.yml").exists():
                existing = read_bug(bug_dir)
                if existing.status != Status.OPEN:
                    summary["preserved"] += 1
                    continue
                # refresh: keep lifecycle fields, refresh scalars + content
                stamped = replace(rec, fetched_at=_now(), status=Status.OPEN,
                                  attempts=existing.attempts, fixed_pr=existing.fixed_pr,
                                  skip_reason=existing.skip_reason)
                write_bug(bug_dir, stamped)
                summary["refreshed"] += 1
            else:
                stamped = replace(rec, fetched_at=_now(), status=Status.OPEN, attempts=0)
                write_bug(bug_dir, stamped)
                summary["new"] += 1
    summary["all_failed"] = attempted > 0 and len(summary["errors"]) >= attempted
    return summary
