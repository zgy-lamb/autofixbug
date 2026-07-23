from autofixbug.model import Status, BugRecord, classify_area

def test_status_roundtrip():
    assert Status.from_str("open") is Status.OPEN
    assert Status.from_str("in_progress") is Status.IN_PROGRESS
    assert Status.from_str("fixed") is Status.FIXED
    assert Status.from_str("skipped") is Status.SKIPPED
    assert Status.OPEN.value == "open"

def test_bugrecord_defaults():
    r = BugRecord(id="GH-1", source="github", source_ref="u/r#1", title="boom",
                  severity="medium", area="unknown", status=Status.OPEN,
                  fetched_at="2026-07-23T00:00:00Z", description="it broke")
    assert r.attempts == 0 and r.fixed_pr is None and r.skip_reason is None
    assert r.steps == ""  # content fields default empty

def test_classify_area():
    kws = ["ui", "click", "button"]
    assert classify_area("clicking the login button breaks", kws) == "frontend"
    assert classify_area("null pointer in parser", kws) == "unknown"
