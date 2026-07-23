from dataclasses import replace
from autofixbug.fetch import fetch_bugs
from autofixbug.io import write_bug, read_bug
from autofixbug.model import BugRecord, Status

# re-use the helpers defined in conftest at module level
from conftest import make_project, rec, DummyAdapter  # noqa: E402  (tests/ is on sys.path via pytest rootdir import)


def _set_records(records):
    DummyAdapter.records = records


def test_new_bug_written_open(tmp_path):
    root, cfg = make_project(tmp_path)
    _set_records([rec(id="ZZ-1")])
    summary = fetch_bugs(root, cfg)
    assert summary["new"] == 1 and summary["refreshed"] == 0
    bug = read_bug(root / "bugs" / "ZZ-1")
    assert bug.status is Status.OPEN and bug.attempts == 0

def test_open_refresh_preserves_lifecycle(tmp_path):
    root, cfg = make_project(tmp_path)
    # seed an open bug that already has attempts (mid-retry)
    write_bug(root / "bugs" / "ZZ-1", rec(id="ZZ-1", attempts=2, fixed_pr=None))
    _set_records([rec(id="ZZ-1", title="updated title")])
    summary = fetch_bugs(root, cfg)
    assert summary["refreshed"] == 1
    bug = read_bug(root / "bugs" / "ZZ-1")
    assert bug.title == "updated title" and bug.attempts == 2  # title refreshed, attempts preserved

def test_nonopen_is_preserved_not_overwritten(tmp_path):
    root, cfg = make_project(tmp_path)
    write_bug(root / "bugs" / "ZZ-1", rec(id="ZZ-1", status=Status.FIXED, fixed_pr="https://pr/1"))
    _set_records([rec(id="ZZ-1", title="SHOULD NOT WIN")])
    summary = fetch_bugs(root, cfg)
    assert summary["preserved"] == 1
    assert (root / "bugs" / "ZZ-1" / "bug.md").read_text().splitlines()[0] != "# ZZ-1: SHOULD NOT WIN"

def test_adapter_error_does_not_abort(tmp_path, monkeypatch):
    root, cfg = make_project(tmp_path)
    def boom(ctx):
        raise RuntimeError("gh down")
    monkeypatch.setattr(DummyAdapter, "fetch", lambda self, ctx: boom(ctx))
    summary = fetch_bugs(root, cfg)
    assert summary["errors"] and "gh down" in summary["errors"][0]
