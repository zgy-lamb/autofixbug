from pathlib import Path
from autofixbug.adapters.base import AdapterCtx, register
from autofixbug.config import Config, load_config
from autofixbug.model import BugRecord, Status


class DummyAdapter:
    """Test adapter returning canned records (also exercises the pluggable seam)."""
    name = "dummy"
    prefix = "ZZ"
    records: list[BugRecord] = []
    def fetch(self, ctx):
        from dataclasses import replace
        return list(DummyAdapter.records)


# Register at import time so the dummy adapter is available to every test that
# dispatches via the registry (e.g. test_integration runs `autofixbug fetch`
# without calling make_project first). Idempotent — make_project re-registers.
register(DummyAdapter())


def make_project(tmp_path) -> tuple[Path, Config]:
    (tmp_path / ".autofixbug").mkdir()
    (tmp_path / ".autofixbug" / "config.yml").write_text(
        "project: {name: T, language: any}\n"
        "fetch:\n  sources:\n    - {name: dummy, adapter: dummy, enabled: true}\n")
    register(DummyAdapter())
    return tmp_path, load_config(tmp_path)


def rec(**over):
    base = dict(id="ZZ-1", source="dummy", source_ref="x", title="t", severity="low",
                area="unknown", status=Status.OPEN, fetched_at="2026-07-23T00:00:00Z",
                description="d")
    base.update(over)
    return BugRecord(**base)
