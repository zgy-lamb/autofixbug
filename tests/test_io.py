from pathlib import Path
from autofixbug.io import write_bug, read_bug, iter_bug_dirs
from autofixbug.model import BugRecord, Status

def _rec(**over):
    base = dict(id="GH-1", source="github", source_ref="https://x/1", title="boom",
                severity="high", area="backend", status=Status.OPEN,
                fetched_at="2026-07-23T00:00:00Z", description="it broke",
                steps="1. do thing", expected="works", actual="crash", attempts=2)
    base.update(over)
    return BugRecord(**base)

def test_write_then_read_roundtrips_scalars(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec())
    back = read_bug(bd)
    assert back.id == "GH-1" and back.severity == "high" and back.area == "backend"
    assert back.status is Status.OPEN and back.attempts == 2

def test_bug_md_contains_sections(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec())
    text = (bd / "bug.md").read_text()
    assert "# GH-1: boom" in text
    assert "## Description" in text and "it broke" in text
    assert "## Steps to reproduce" in text and "1. do thing" in text

def test_meta_yml_has_status_and_lifecycle(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec(status=Status.SKIPPED, skip_reason="verify_failed", fixed_pr=None))
    meta = (bd / "meta.yml").read_text()
    assert "status: skipped" in meta
    assert "skip_reason: verify_failed" in meta
    assert "attempts: '2'" in meta or "attempts: 2" in meta

def test_iter_bug_dirs_lists_only_with_meta(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1"))
    write_bug(bugs / "GH-2", _rec(id="GH-2"))
    (bugs / "GH-3").mkdir(parents=True)  # no meta.yml yet
    names = sorted(p.name for p in iter_bug_dirs(bugs))
    assert names == ["GH-1", "GH-2"]
