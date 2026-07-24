from autofixbug.cli import main
from autofixbug.io import write_bug
from autofixbug.model import BugRecord, Status
from conftest import make_project, rec, DummyAdapter  # noqa: E402


def test_fetch_then_next_then_verify(tmp_path, capsys):
    root, cfg = make_project(tmp_path)
    DummyAdapter.records = [rec(id="ZZ-1", severity="critical")]
    assert main(["fetch", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert "new" in out and "1" in out
    # next sees the fetched bug
    assert main(["next", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert "ZZ-1" in out and "branch: autofixbug/ZZ-1" in out

def test_next_returns_1_when_empty(tmp_path):
    root, _ = make_project(tmp_path)
    assert main(["next", "--project", str(root)]) == 1

def test_verify_exit_codes(tmp_path):
    d = tmp_path / ".autofixbug"; d.mkdir()
    (d / "config.yml").write_text("project: {name: T, build_cmd: 'true', test_cmd: 'true'}\n")
    assert main(["verify", "--project", str(tmp_path)]) == 0
    (d / "config.yml").write_text("project: {name: T, build_cmd: 'false'}\n")
    assert main(["verify", "--project", str(tmp_path)]) == 1

def test_triage_prints_report(tmp_path, capsys):
    root, _ = make_project(tmp_path)
    write_bug(root / "bugs" / "ZZ-1",
              rec(id="ZZ-1", severity="high", area="backend"))
    assert main(["triage", "--project", str(root)]) == 0
    assert "ZZ-1" in capsys.readouterr().out

def test_fetch_exit_1_only_when_all_sources_fail(tmp_path, monkeypatch):
    root, _ = make_project(tmp_path)  # one `dummy` source
    original_fetch = DummyAdapter.fetch

    # All enabled sources fail -> exit 1 (CI must skip commit step)
    def boom(self, ctx):
        raise RuntimeError("gh down")
    monkeypatch.setattr(DummyAdapter, "fetch", boom)
    DummyAdapter.records = []
    assert main(["fetch", "--project", str(root)]) == 1

    # Restore + succeed on the same single source -> exit 0 (partial/success)
    monkeypatch.setattr(DummyAdapter, "fetch", original_fetch)
    DummyAdapter.records = [rec(id="ZZ-1")]
    assert main(["fetch", "--project", str(root)]) == 0
