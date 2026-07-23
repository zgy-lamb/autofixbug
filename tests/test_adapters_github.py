import json
from pathlib import Path
from autofixbug.adapters.base import AdapterCtx, resolve_adapter
from autofixbug.adapters import github_issues  # noqa: F401
from autofixbug.config import Config
from autofixbug.model import Status

SAMPLE = json.dumps([
    {"number": 123, "title": "Crash on login", "body": "clicking the login button throws",
     "url": "https://github.com/o/r/issues/123", "labels": [{"name": "bug"}, {"name": "high"}]},
    {"number": 124, "title": "Parser NPE", "body": "null pointer in parser",
     "url": "https://github.com/o/r/issues/124", "labels": [{"name": "bug"}]},
])

def _ctx(run_gh):
    cfg = Config(raw={"triage": {"frontend_keywords": ["click", "button"]},
                      "fetch": {"sources": [{"name": "github", "adapter": "github_issues",
                                             "labels": ["bug"]}]}}, root=Path("."))
    return AdapterCtx(cfg, run_gh)

def test_fetch_maps_fields_and_severity_and_area():
    az = resolve_adapter("github_issues")
    recs = az.fetch(_ctx(lambda a: SAMPLE))
    by_id = {r.id: r for r in recs}
    r123 = by_id["GH-123"]
    assert r123.source_ref == "https://github.com/o/r/issues/123"
    assert r123.severity == "high" and r123.area == "frontend"
    r124 = by_id["GH-124"]
    assert r124.severity == "medium" and r124.area == "unknown"
    assert all(r.status is Status.OPEN and r.attempts == 0 for r in recs)

def test_run_gh_called_with_labels():
    seen = {}
    def run_gh(args):
        seen["args"] = args
        return SAMPLE
    resolve_adapter("github_issues").fetch(_ctx(run_gh))
    assert "issue" in seen["args"] and "list" in seen["args"]
    assert "--label" in seen["args"]
