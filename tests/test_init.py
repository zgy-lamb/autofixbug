from autofixbug.init_project import scaffold
from autofixbug.cli import main

def test_scaffold_creates_tree(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    afb = scaffold(tmp_path)
    assert afb == tmp_path / ".autofixbug"
    assert (afb / "config.yml").exists()
    assert (tmp_path / "bugs").is_dir()
    assert (tmp_path / ".claude" / "skills" / "autofixbug" / "SKILL.md").exists()
    assert (tmp_path / ".github" / "workflows" / "autofixbug-fetch.yml").exists()
    assert "language: python" in (afb / "config.yml").read_text()

def test_scaffold_idempotent_keeps_config(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    scaffold(tmp_path)
    cfg = tmp_path / ".autofixbug" / "config.yml"
    cfg.write_text("project: {name: CUSTOM}\n")
    scaffold(tmp_path)
    assert "CUSTOM" in cfg.read_text()

def test_cli_init(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    assert main(["init", "--project", str(tmp_path)]) == 0
    assert (tmp_path / ".autofixbug" / "config.yml").exists()

def test_detect_language(tmp_path):
    from autofixbug.languages import detect_language
    (tmp_path / "CMakeLists.txt").write_text("")
    assert detect_language(tmp_path) == "cpp"
    import shutil
    p = tmp_path / "py"; (p / "x").mkdir(parents=True)
    (p / "pyproject.toml").write_text("")
    assert detect_language(p) == "python"
