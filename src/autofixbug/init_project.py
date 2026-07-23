from __future__ import annotations
import shutil
from pathlib import Path
from .languages import detect_language

_TEMPLATES = Path(__file__).resolve().parents[2] / "templates"

_BUILD_TEST = {
    "cpp": ("cmake --build build", "ctest --test-dir build --output-on-failure"),
    "python": ("pip install -e .", "pytest -q"),
    "multi": ("", ""),
    "any": ("", ""),
}


def _render_config(language: str) -> str:
    build, test = _BUILD_TEST.get(language, ("", ""))
    return (
        "project:\n"
        f"  name: CHANGE_ME\n  language: {language}\n"
        f"  build_cmd: '{build}'\n  test_cmd: '{test}'\n"
        "fetch:\n  sources:\n"
        "    - { name: github, adapter: github_issues, enabled: true, labels: [bug, autofix] }\n"
        "verify:\n  adapter: build_test\n  require_repro_test: false\n"
        "run:\n  pr_cap_per_run: 3\n  verify_retries: 2\n"
        "triage:\n  severity_order: [critical, high, medium, low]\n"
        "  frontend_keywords: [ui, click, button, layout, render, css, visual, responsive]\n"
    )


def scaffold(project_root: Path, language: str | None = None) -> Path:
    language = language or detect_language(project_root)
    afb = project_root / ".autofixbug"
    afb.mkdir(parents=True, exist_ok=True)
    cfg = afb / "config.yml"
    if not cfg.exists():                       # idempotent: never clobber existing config
        cfg.write_text(_render_config(language))

    bugs = project_root / "bugs"
    bugs.mkdir(parents=True, exist_ok=True)
    (bugs / ".gitkeep").touch(exist_ok=True)

    skill_dst = project_root / ".claude" / "skills" / "autofixbug"
    skill_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy(_TEMPLATES / "skill" / "autofixbug" / "SKILL.md", skill_dst / "SKILL.md")

    ci_dst = project_root / ".github" / "workflows"
    ci_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy(_TEMPLATES / "ci" / "autofixbug-fetch.yml", ci_dst / "autofixbug-fetch.yml")
    return afb
