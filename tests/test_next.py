from pathlib import Path
from autofixbug.config import Config
from autofixbug.io import write_bug
from autofixbug.model import BugRecord, Status
from autofixbug.next import pick_next

def _rec(**over):
    base = dict(id="GH-1", source="s", source_ref="x", title="t", severity="medium",
                area="unknown", status=Status.OPEN, fetched_at="2026-01-01", description="d")
    base.update(over)
    return BugRecord(**base)

def _cfg(root):
    return Config(raw={}, root=root)

def test_picks_highest_severity_open_fixable(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", severity="low"))
    write_bug(bugs / "GH-2", _rec(id="GH-2", severity="critical"))
    head = pick_next(bugs, _cfg(tmp_path))
    assert head is not None and head.id == "GH-2"

def test_returns_none_when_nothing_fixable(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", area="frontend"))  # not fixable
    assert pick_next(bugs, _cfg(tmp_path)) is None

def test_skips_in_progress_and_skipped(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", status=Status.IN_PROGRESS))
    write_bug(bugs / "GH-2", _rec(id="GH-2", status=Status.SKIPPED))
    assert pick_next(bugs, _cfg(tmp_path)) is None
