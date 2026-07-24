from autofixbug.config import load_config

CONFIG_YML = """
project:
  name: Demo
  language: python
  build_cmd: 'pip install -e .'
  test_cmd: 'pytest -q'
fetch:
  sources:
    - { name: github, adapter: github_issues, enabled: true, labels: [bug, autofix] }
verify:
  adapter: build_test
  require_repro_test: false
run:
  pr_cap_per_run: 5
  verify_retries: 2
triage:
  severity_order: [critical, high, medium, low]
  frontend_keywords: [ui, click, button]
"""

def test_load_and_access(tmp_path):
    d = tmp_path / ".autofixbug"; d.mkdir()
    (d / "config.yml").write_text(CONFIG_YML)
    cfg = load_config(tmp_path)
    assert cfg.project_name == "Demo"
    assert cfg.language == "python"
    assert cfg.build_cmd == "pip install -e ."
    assert cfg.pr_cap_per_run == 5 and cfg.verify_retries == 2
    assert cfg.sources[0]["adapter"] == "github_issues"
    assert cfg.verify_adapter == "build_test"
    assert cfg.require_repro_test is False
    assert cfg.severity_order == ["critical", "high", "medium", "low"]

def test_defaults_when_keys_absent(tmp_path):
    d = tmp_path / ".autofixbug"; d.mkdir()
    (d / "config.yml").write_text("project: {name: T, language: any}\n")
    cfg = load_config(tmp_path)
    assert cfg.pr_cap_per_run == 3 and cfg.verify_retries == 2
    assert cfg.verify_adapter == "build_test"
    assert cfg.sources == []
    assert cfg.severity_order == ["critical", "high", "medium", "low"]
    assert cfg.frontend_keywords == ["ui", "click", "button", "layout", "render", "css", "visual", "responsive"]

def test_missing_config_raises(tmp_path):
    import pytest
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path)

def test_null_sections_dont_crash(tmp_path):
    d = tmp_path / ".autofixbug"; d.mkdir()
    (d / "config.yml").write_text("project: null\nfetch: null\n")
    cfg = load_config(tmp_path)
    # `project: null` falls back to defaults; `fetch: null` -> no sources
    assert cfg.project_name == "project"
    assert cfg.language == "any"
    assert cfg.sources == []
