from pathlib import Path
from autofixbug.config import Config
from autofixbug.model import BugRecord, Status
from autofixbug.triage import auto_fixable, rank, triage_report

def _cfg():
    return Config(raw={}, root=Path("."))

def bug(id, severity="medium", area="unknown", status=Status.OPEN, fetched="2026-01-01"):
    return BugRecord(id=id, source="s", source_ref="x", title=id, severity=severity,
                     area=area, status=status, fetched_at=fetched)

def test_rank_orders_by_severity_then_fetched_then_id():
    bugs = [bug("GH-3", severity="low"), bug("GH-1", severity="critical"),
            bug("GH-2", severity="critical", fetched="2025-01-01"),
            bug("GH-4", severity="critical", fetched="2025-01-01")]
    ordered = [b.id for b in rank(bugs, _cfg())]
    # critical before low; among critical, earlier fetched first; tie -> id
    assert ordered == ["GH-2", "GH-4", "GH-1", "GH-3"]

def test_rank_excludes_non_open():
    bugs = [bug("GH-1", status=Status.FIXED), bug("GH-2"), bug("GH-3", status=Status.SKIPPED)]
    assert [b.id for b in rank(bugs, _cfg())] == ["GH-2"]

def test_auto_fixable_excludes_frontend():
    assert auto_fixable(bug("GH-1", area="backend"), _cfg()) is True
    assert auto_fixable(bug("GH-1", area="unknown"), _cfg()) is True
    assert auto_fixable(bug("GH-1", area="frontend"), _cfg()) is False

def test_report_marks_frontend_as_not_fixable():
    bugs = [bug("GH-1", area="frontend"), bug("GH-2", area="backend")]
    text = triage_report(bugs, _cfg())
    assert "GH-1" in text and "GH-2" in text
    assert "frontend" in text.lower()

def test_report_orders_by_rank():
    # `low` bug is given a lexicographically-smaller id so the OLD id-sort
    # would have put it first; the shared rank key must put `critical` first.
    bugs = [bug("AAA-low", severity="low"), bug("ZZZ-critical", severity="critical")]
    text = triage_report(bugs, _cfg())
    ids = [line.split("\t", 1)[0] for line in text.splitlines()[1:]]
    assert ids[0] == "ZZZ-critical" and ids[1] == "AAA-low"
