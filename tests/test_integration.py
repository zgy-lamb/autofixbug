import subprocess
from pathlib import Path
from autofixbug.cli import main
from autofixbug.io import read_bug
from autofixbug.model import Status
from conftest import make_project, rec, DummyAdapter  # noqa: E402


def test_full_chain_init_fetch_triage_next_verify(tmp_path):
    # a tiny project with a working build/test so verify passes
    root = tmp_path / "proj"
    root.mkdir()
    (root / "pyproject.toml").write_text("[project]\nname='p'\nversion='0'\nrequires-python='>=3.10'\n")
    (root / "conftest.py").write_text("")  # so pytest collects nothing harmlessly
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)

    # init scaffolds config + skill + CI + bugs/
    assert main(["init", "--project", str(root)]) == 0
    # point config at the dummy adapter and a trivial build/test
    (root / ".autofixbug" / "config.yml").write_text(
        "project: {name: p, language: python, build_cmd: 'true', test_cmd: 'true'}\n"
        "fetch:\n  sources:\n    - {name: dummy, adapter: dummy, enabled: true}\n")

    DummyAdapter.records = [rec(id="ZZ-1", severity="critical", area="backend")]
    assert main(["fetch", "--project", str(root)]) == 0
    assert read_bug(root / "bugs" / "ZZ-1").status is Status.OPEN

    assert main(["triage", "--project", str(root)]) == 0
    assert main(["next", "--project", str(root)]) == 0
    assert main(["verify", "--project", str(root)]) == 0


def test_dummy_adapter_is_pluggable(tmp_path):
    root, _ = make_project(tmp_path)
    # the dummy adapter is registered and fetch dispatches to it (seam proven)
    DummyAdapter.records = [rec(id="ZZ-9")]
    assert main(["fetch", "--project", str(root)]) == 0
    assert (root / "bugs" / "ZZ-9" / "meta.yml").exists()
