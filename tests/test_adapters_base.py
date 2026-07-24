from autofixbug.adapters.base import FetchAdapter, AdapterCtx, register, resolve_adapter
from autofixbug.config import Config
from autofixbug.model import BugRecord, Status
from pathlib import Path

class _Dummy:
    name = "dummy"
    prefix = "ZZ"
    def fetch(self, ctx):
        return [BugRecord(id="ZZ-1", source="dummy", source_ref="x", title="t",
                          severity="low", area="unknown", status=Status.OPEN,
                          fetched_at="now", description="d")]

def test_register_and_resolve():
    register(_Dummy())
    az = resolve_adapter("dummy")
    assert az is not None and az.prefix == "ZZ"
    ctx = AdapterCtx(Config(raw={}, root=Path(".")), run_gh=lambda a: "[]")
    recs = az.fetch(ctx)
    assert recs[0].id == "ZZ-1"

def test_resolve_unknown_returns_none():
    assert resolve_adapter("nope-nope") is None
