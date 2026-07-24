# autofixbug Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the reusable `autofixbug` Python CLI engine that pulls bug descriptions from sources (v1: GitHub Issues) into a normalized `bugs/<id>/` contract, ranks them, verifies via build+test, and feeds a `/autofixbug` AI fix loop — deterministic, unit-tested, no LLM inside.

**Architecture:** Deterministic engine drives a normalized `bugs/<id>/{bug.md, meta.yml}` contract. `fetch` adapters (pluggable registry; v1 = GitHub Issues) pull sources → engine writes `bugs/` preserving non-`open` lifecycle state. `triage`/`next` rank and pick; `verify` runs build+test (pluggable verifier registry; v1 = build+test). CLI commands `init/fetch/triage/next/verify` are thin wrappers. All project-specifics live as data in `.autofixbug/config.yml`. A CI workflow runs only `fetch`+`triage` on a schedule (no LLM); the AI fix loop lives in a `/autofixbug` skill template.

**Tech Stack:** Python ≥3.10, `pyyaml`, `pytest`, `hatchling` build backend, src layout, argparse CLI.

## Global Constraints

- **Target dir:** `/home/mslam/autofixbug/` (already a git repo; the spec lives at `docs/superpowers/specs/2026-07-23-autofixbug-design.md`). Do **not** `git init` — it exists. Commits append to it.
- **Python ≥3.10.** Runtime dep: `pyyaml`. Dev dep: `pytest`. Build backend: `hatchling`, src layout.
- **CLI entry point:** `autofixbug = "autofixbug.cli:main"` (console script).
- **No LLM in the engine.** The `/autofixbug` skill (a template, Task 12) drives the AI; the engine only fetches/triages/verifies.
- **Status lifecycle ownership:** `fetch` only ever writes `status: open` (on create) or preserves an existing status; the **skill** is the sole thing that advances status. `fetch` never overwrites a non-`open` bug. (See Task 7.)
- **Bug id = `<PREFIX>-<source_id>`** (e.g. `GH-123`). Prefix identifies the source (`GH`=GitHub Issues, `YX`=云效, `OCT`=Octane). Stable across runs.
- **Severity default:** `medium` when no severity label is found. Severity order: `critical > high > medium > low`.
- **`area` is a heuristic** (`frontend`/`unknown`, written by `fetch`). `auto_fixable = area != "frontend"`. Humans may override `area` in `meta.yml`.
- **Run defaults:** `pr_cap_per_run=3`, `verify_retries=2`.
- **`build_cmd`/`test_cmd` run through a shell** — safe only because they come from the project's own committed `config.yml` (trusted, like a Makefile). Never interpolate untrusted input.
- **DRY, YAGNI, TDD, frequent commits.** Every task ends green + committed.

## Locked Public API (all tasks implement against these names)

```
autofixbug.model:  Status(str, Enum): OPEN="open", IN_PROGRESS="in_progress", FIXED="fixed", SKIPPED="skipped"
                   Status.from_str(s) -> Status
                   BugRecord(id, source, source_ref, title, severity, area, status, fetched_at,
                             description="", steps="", expected="", actual="",
                             fixed_pr=None, skip_reason=None, attempts=0)        # frozen dataclass
                   classify_area(text, keywords) -> str                          # "frontend" | "unknown"
autofixbug.config: Config(raw, root) props: project_name, language, build_cmd, test_cmd,
                   sources (list[dict]), verify_adapter, require_repro_test,
                   pr_cap_per_run, verify_retries, severity_order, frontend_keywords
                   load_config(root) -> Config
autofixbug.io:     write_bug(bug_dir: Path, rec: BugRecord) -> None             # writes bug.md + meta.yml
                   read_bug(bug_dir: Path) -> BugRecord                          # scalars from meta.yml; content blank
                   iter_bug_dirs(bugs_dir: Path) -> Iterator[Path]               # dirs containing meta.yml
autofixbug.adapters.base:  FetchAdapter(Protocol): name:str, prefix:str, fetch(ctx) -> list[BugRecord]
                           AdapterCtx(config, run_gh)            # run_gh(args: list[str]) -> str
                           register(adapter) -> adapter ; resolve_adapter(name) -> FetchAdapter | None
autofixbug.adapters.github_issues:  GitHubIssuesAdapter   (name="github_issues", prefix="GH")
autofixbug.fetch:  fetch_bugs(root, config, source_filter=None, run_gh=None) -> dict
                   # {"new":N, "refreshed":N, "preserved":N, "errors":[...]}
autofixbug.verify: VerifyResult(passed: bool, output: str)
                   Verifier(Protocol): name:str, verify(ctx) -> VerifyResult
                   register_verifier(v) ; resolve_verifier(name) -> Verifier | None
                   BuildTestVerifier   (name="build_test")
                   run_verify(config) -> bool                # CLI convenience: build_cmd then test_cmd
autofixbug.triage: auto_fixable(bug: BugRecord, config) -> bool
                   rank(bugs: list[BugRecord], config) -> list[BugRecord]        # status==open only, sorted
                   triage_report(bugs: list[BugRecord], config) -> str
autofixbug.next:   pick_next(bugs_dir: Path, config) -> BugRecord | None         # open + auto_fixable, head of rank
autofixbug.languages: detect_language(root) -> str        # "cpp" | "python" | "multi" | "any"
autofixbug.init_project: scaffold(project_root, language=None) -> Path           # creates .autofixbug/ + skill + CI + bugs/
autofixbug.cli:    main(argv=None) -> int
```

## File Structure (what each file owns)

```
/home/mslam/autofixbug/
├── pyproject.toml                 # hatchling, deps, console script
├── .gitignore
├── README.md
├── src/autofixbug/
│   ├── __init__.py
│   ├── model.py                   # Status, BugRecord, classify_area (pure data + heuristic)
│   ├── config.py                  # Config + load_config + defaults
│   ├── io.py                      # write_bug / read_bug / iter_bug_dirs (bug.md + meta.yml)
│   ├── fetch.py                   # adapter dispatch + write-with-status-preservation + summary
│   ├── triage.py                  # auto_fixable, rank, triage_report
│   ├── next.py                    # pick_next (open+fixable, head of rank)
│   ├── verify.py                  # Verifier registry + BuildTestVerifier + run_verify
│   ├── languages.py               # detect_language
│   ├── init_project.py            # scaffold target repo from templates/
│   ├── cli.py                     # argparse: init/fetch/triage/next/verify
│   └── adapters/
│       ├── __init__.py            # imports submodules so they self-register
│       ├── base.py                # FetchAdapter Protocol + AdapterCtx + registry
│       └── github_issues.py       # v1 adapter (gh issue list)
├── templates/                     # scaffolded into projects by `init`
│   ├── config.yml
│   ├── skill/autofixbug/SKILL.md
│   └── ci/autofixbug-fetch.yml
└── tests/
    ├── conftest.py                # tmp-project + git helpers
    ├── fixtures/                  # buggy-project, sample gh JSON, configs
    └── test_*.py
```

---

## Task 1: Repo skeleton + packaging

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `README.md`, `src/autofixbug/__init__.py`, `src/autofixbug/cli.py`, `tests/test_smoke.py`
- **Do NOT create `tests/__init__.py`.** Later tasks (7/11/13) import helpers via `from conftest import ...`, which requires `tests/` to be a rootdir on `sys.path` (pytest prepend import mode) — i.e. NOT a package. Making `tests/` a package breaks those imports.

**Interfaces:**
- Produces: `autofixbug.cli.main(argv=None) -> int` (`--help` only, for this task); a console script `autofixbug`.

- [ ] **Step 1: Write the failing test**

`tests/test_smoke.py`:
```python
from autofixbug.cli import main

def test_help_exits_zero(capsys):
    try:
        main(["--help"])
    except SystemExit as e:
        assert e.code == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /home/mslam/autofixbug && python -m pytest tests/test_smoke.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'autofixbug'`

- [ ] **Step 3: Write minimal implementation**

`pyproject.toml`:
```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "autofixbug"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = ["pyyaml"]

[project.scripts]
autofixbug = "autofixbug.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/autofixbug"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
norecursedirs = ["tests/fixtures"]
```

`src/autofixbug/__init__.py`:
```python
__version__ = "0.1.0"
```

`src/autofixbug/cli.py`:
```python
import argparse
import sys

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="autofixbug", description="Reusable auto-bug-fix engine")
    p.parse_args(argv)
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

`.gitignore`:
```
__pycache__/
*.pyc
.venv/
*.egg-info/
dist/
build/
.pytest_cache/
.superpowers/
bugs/
.autofixbug/
```

`README.md`:
```markdown
# autofixbug

Reusable auto-bug-fix engine. Pulls bug descriptions into `bugs/<id>/`, ranks them,
and feeds a `/autofixbug` AI loop that opens verified PRs. The engine itself
contains no LLM. See `docs/superpowers/specs/2026-07-23-autofixbug-design.md` for
the design and this plan for the build.
```

`tests/__init__.py`: **do not create** (see Files note above).

- [ ] **Step 4: Install + run test to verify it passes**

Run:
```bash
cd /home/mslam/autofixbug
pip install -e . -q
python -m pytest tests/test_smoke.py -q
autofixbug --help
```
Expected: test PASS; `autofixbug --help` prints usage and exits 0.

- [ ] **Step 5: Commit**

```bash
cd /home/mslam/autofixbug
git add pyproject.toml .gitignore README.md src tests
git commit -m "feat: package skeleton with autofixbug console script"
```

---

## Task 2: Core data model (`model.py`)

**Files:**
- Create: `src/autofixbug/model.py`, `tests/test_model.py`

**Interfaces:**
- Produces: `Status` (str enum + `from_str`), `BugRecord` (frozen dataclass with lifecycle defaults), `classify_area(text, keywords)`.

- [ ] **Step 1: Write the failing test**

`tests/test_model.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_model.py -q`
Expected: FAIL — `ModuleNotFoundError` / missing names.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/model.py`:
```python
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Status(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    FIXED = "fixed"
    SKIPPED = "skipped"

    @classmethod
    def from_str(cls, s: str) -> "Status":
        return cls(s)


@dataclass(frozen=True)
class BugRecord:
    id: str                       # "<PREFIX>-<source_id>", e.g. "GH-123"
    source: str                   # adapter name, e.g. "github"
    source_ref: str               # upstream link, e.g. issue url
    title: str
    severity: str                 # "critical" | "high" | "medium" | "low"
    area: str                     # "backend" | "frontend" | "unknown"
    status: Status
    fetched_at: str               # iso8601
    description: str = ""
    steps: str = ""
    expected: str = ""
    actual: str = ""
    fixed_pr: Optional[str] = None
    skip_reason: Optional[str] = None
    attempts: int = 0


def classify_area(text: str, keywords: list[str]) -> str:
    low = (text or "").lower()
    return "frontend" if any(k.lower() in low for k in keywords) else "unknown"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_model.py -q`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/model.py tests/test_model.py
git commit -m "feat(model): Status enum, BugRecord, classify_area"
```

---

## Task 3: Config loading (`config.py`)

**Files:**
- Create: `src/autofixbug/config.py`, `tests/test_config.py`

**Interfaces:**
- Produces: `Config(raw, root)` with all properties + defaults; `load_config(root) -> Config`.

- [ ] **Step 1: Write the failing test**

`tests/test_config.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_config.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/config.py`:
```python
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import yaml

DEFAULT_FRONTEND_KEYWORDS = ["ui", "click", "button", "layout", "render", "css", "visual", "responsive"]


@dataclass
class Config:
    raw: dict
    root: Path

    def _project(self) -> dict:
        return self.raw.get("project", {})

    @property
    def project_name(self) -> str:
        return self._project().get("name", "project")

    @property
    def language(self) -> str:
        return self._project().get("language", "any")

    @property
    def build_cmd(self) -> Optional[str]:
        return self._project().get("build_cmd")

    @property
    def test_cmd(self) -> Optional[str]:
        return self._project().get("test_cmd")

    @property
    def sources(self) -> list[dict]:
        return self.raw.get("fetch", {}).get("sources", []) or []

    def _verify(self) -> dict:
        return self.raw.get("verify", {}) or {}

    @property
    def verify_adapter(self) -> str:
        return self._verify().get("adapter", "build_test")

    @property
    def require_repro_test(self) -> bool:
        return bool(self._verify().get("require_repro_test", False))

    def _run(self) -> dict:
        return self.raw.get("run", {}) or {}

    @property
    def pr_cap_per_run(self) -> int:
        return int(self._run().get("pr_cap_per_run", 3))

    @property
    def verify_retries(self) -> int:
        return int(self._run().get("verify_retries", 2))

    def _triage(self) -> dict:
        return self.raw.get("triage", {}) or {}

    @property
    def severity_order(self) -> list[str]:
        return list(self._triage().get("severity_order", ["critical", "high", "medium", "low"]))

    @property
    def frontend_keywords(self) -> list[str]:
        return list(self._triage().get("frontend_keywords", DEFAULT_FRONTEND_KEYWORDS))


def load_config(project_root: Path) -> Config:
    cfg_path = project_root / ".autofixbug" / "config.yml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"no .autofixbug/config.yml under {project_root} — run `autofixbug init`")
    with cfg_path.open() as fh:
        raw = yaml.safe_load(fh) or {}
    return Config(raw=raw, root=project_root)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_config.py -q`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/config.py tests/test_config.py
git commit -m "feat(config): load .autofixbug/config.yml with defaults"
```

---

## Task 4: Bug IO — `bug.md` + `meta.yml` (`io.py`)

**Files:**
- Create: `src/autofixbug/io.py`, `tests/test_io.py`

**Interfaces:**
- Consumes: `BugRecord`, `Status` (Task 2).
- Produces: `write_bug(bug_dir, rec)`, `read_bug(bug_dir) -> BugRecord`, `iter_bug_dirs(bugs_dir)`.
- `meta.yml` holds the scalar fields; `bug.md` holds human content (Description/Steps/Expected/Actual). `read_bug` reconstructs scalars from `meta.yml` (content fields are left blank — the engine ranks off scalars; the skill reads `bug.md` directly for full content).

- [ ] **Step 1: Write the failing test**

`tests/test_io.py`:
```python
from pathlib import Path
from autofixbug.io import write_bug, read_bug, iter_bug_dirs
from autofixbug.model import BugRecord, Status

def _rec(**over):
    base = dict(id="GH-1", source="github", source_ref="https://x/1", title="boom",
                severity="high", area="backend", status=Status.OPEN,
                fetched_at="2026-07-23T00:00:00Z", description="it broke",
                steps="1. do thing", expected="works", actual="crash", attempts=2)
    base.update(over)
    return BugRecord(**base)

def test_write_then_read_roundtrips_scalars(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec())
    back = read_bug(bd)
    assert back.id == "GH-1" and back.severity == "high" and back.area == "backend"
    assert back.status is Status.OPEN and back.attempts == 2

def test_bug_md_contains_sections(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec())
    text = (bd / "bug.md").read_text()
    assert "# GH-1: boom" in text
    assert "## Description" in text and "it broke" in text
    assert "## Steps to reproduce" in text and "1. do thing" in text

def test_meta_yml_has_status_and_lifecycle(tmp_path):
    bd = tmp_path / "bugs" / "GH-1"
    write_bug(bd, _rec(status=Status.SKIPPED, skip_reason="verify_failed", fixed_pr=None))
    meta = (bd / "meta.yml").read_text()
    assert "status: skipped" in meta
    assert "skip_reason: verify_failed" in meta
    assert "attempts: '2'" in meta or "attempts: 2" in meta

def test_iter_bug_dirs_lists_only_with_meta(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1"))
    write_bug(bugs / "GH-2", _rec(id="GH-2"))
    (bugs / "GH-3").mkdir(parents=True)  # no meta.yml yet
    names = sorted(p.name for p in iter_bug_dirs(bugs))
    assert names == ["GH-1", "GH-2"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_io.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/io.py`:
```python
from __future__ import annotations
from pathlib import Path
from typing import Iterator
import yaml
from .model import BugRecord, Status


def _meta_dict(rec: BugRecord) -> dict:
    return {
        "id": rec.id,
        "source": rec.source,
        "source_ref": rec.source_ref,
        "title": rec.title,
        "severity": rec.severity,
        "area": rec.area,
        "status": rec.status.value,
        "fetched_at": rec.fetched_at,
        "fixed_pr": rec.fixed_pr,
        "skip_reason": rec.skip_reason,
        "attempts": rec.attempts,
    }


def _bug_md(rec: BugRecord) -> str:
    def section(title: str, body: str) -> str:
        body = body.strip()
        return f"## {title}\n{body if body else '(not provided)'}"
    return (
        f"# {rec.id}: {rec.title}\n\n"
        "## Source\n"
        f"- origin: {rec.source}\n"
        f"- url: {rec.source_ref}\n"
        f"- fetched_at: {rec.fetched_at}\n\n"
        f"{section('Description', rec.description)}\n\n"
        f"{section('Steps to reproduce', rec.steps)}\n\n"
        f"{section('Expected', rec.expected)}\n\n"
        f"{section('Actual', rec.actual)}\n"
    )


def write_bug(bug_dir: Path, rec: BugRecord) -> None:
    bug_dir.mkdir(parents=True, exist_ok=True)
    (bug_dir / "bug.md").write_text(_bug_md(rec))
    (bug_dir / "meta.yml").write_text(yaml.safe_dump(_meta_dict(rec), sort_keys=False))


def read_bug(bug_dir: Path) -> BugRecord:
    with (bug_dir / "meta.yml").open() as fh:
        m = yaml.safe_load(fh) or {}
    return BugRecord(
        id=m["id"], source=m.get("source", ""), source_ref=m.get("source_ref", ""),
        title=m.get("title", ""), severity=m.get("severity", "medium"),
        area=m.get("area", "unknown"), status=Status.from_str(m.get("status", "open")),
        fetched_at=m.get("fetched_at", ""), description="",
        fixed_pr=m.get("fixed_pr"), skip_reason=m.get("skip_reason"),
        attempts=int(m.get("attempts", 0) or 0),
    )


def iter_bug_dirs(bugs_dir: Path) -> Iterator[Path]:
    if not bugs_dir.is_dir():
        return
    for p in sorted(bugs_dir.iterdir()):
        if p.is_dir() and (p / "meta.yml").exists():
            yield p
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_io.py -q`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/io.py tests/test_io.py
git commit -m "feat(io): write/read bug.md + meta.yml, list bug dirs"
```

---

## Task 5: Fetch adapter registry (`adapters/base.py`)

**Files:**
- Create: `src/autofixbug/adapters/__init__.py`, `src/autofixbug/adapters/base.py`, `tests/test_adapters_base.py`

**Interfaces:**
- Produces: `FetchAdapter` Protocol, `AdapterCtx(config, run_gh)`, `register(adapter)`, `resolve_adapter(name)`.
- `run_gh(args) -> str` is the callable adapters use to invoke the `gh` CLI (mockable in tests; real default provided in Task 6/7).

- [ ] **Step 1: Write the failing test**

`tests/test_adapters_base.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_adapters_base.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/adapters/__init__.py`:
```python
from . import github_issues  # noqa: F401  (registers adapters on import)
```

`src/autofixbug/adapters/base.py`:
```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Optional, Callable, TYPE_CHECKING
if TYPE_CHECKING:
    from ..config import Config
    from ..model import BugRecord


@dataclass
class AdapterCtx:
    config: "Config"
    run_gh: Callable[[list[str]], str]


class FetchAdapter(Protocol):
    name: str
    prefix: str
    def fetch(self, ctx: AdapterCtx) -> list["BugRecord"]: ...


_REGISTRY: dict[str, "FetchAdapter"] = {}


def register(adapter: "FetchAdapter") -> "FetchAdapter":
    _REGISTRY[adapter.name] = adapter
    return adapter


def resolve_adapter(name: str) -> Optional["FetchAdapter"]:
    return _REGISTRY.get(name)
```

> Note: `adapters/__init__.py` imports `github_issues`, which is created in Task 6. To keep this task green in isolation, create a one-line stub `src/autofixbug/adapters/github_issues.py` containing only `# placeholder, implemented in Task 6` now; Task 6 replaces it. The test in this task does not rely on it.

Create `src/autofixbug/adapters/github_issues.py` (stub):
```python
# placeholder — implemented in Task 6
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_adapters_base.py -q`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/adapters tests/test_adapters_base.py
git commit -m "feat(adapters): FetchAdapter registry + AdapterCtx"
```

---

## Task 6: GitHub Issues adapter (`adapters/github_issues.py`)

**Files:**
- Modify: `src/autofixbug/adapters/github_issues.py` (replace stub), `tests/test_adapters_github.py`

**Interfaces:**
- Consumes: `FetchAdapter`, `AdapterCtx`, `register` (Task 5); `BugRecord`, `Status`, `classify_area` (Task 2); `config.frontend_keywords`, `config.sources[].labels`.
- Produces: registered `GitHubIssuesAdapter` (`name="github_issues"`, `prefix="GH"`). `fetch(ctx)` calls `ctx.run_gh([...])` for `gh issue list --label <labels> --json number,title,body,url,labels`, parses JSON, and maps each issue to a `BugRecord` (status `OPEN`, attempts 0). Severity from a label matching `critical|high|medium|low`, else `medium`. Area via `classify_area(body, keywords)`.

- [ ] **Step 1: Write the failing test**

`tests/test_adapters_github.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_adapters_github.py -q`
Expected: FAIL — adapter returns nothing (stub).

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/adapters/github_issues.py` (replace stub):
```python
from __future__ import annotations
import json
from ..config import Config
from ..model import BugRecord, Status, classify_area
from .base import AdapterCtx, register

_SEVERITIES = ("critical", "high", "medium", "low")


def _source_cfg(ctx) -> dict:
    for s in ctx.config.sources:
        if s.get("adapter") == "github_issues":
            return s
    return {}


def _severity(labels: list[dict]) -> str:
    names = {(l.get("name") or "").lower() for l in labels}
    for sev in _SEVERITIES:
        if sev in names:
            return sev
    return "medium"


@register
class GitHubIssuesAdapter:
    name = "github_issues"
    prefix = "GH"

    def fetch(self, ctx: AdapterCtx) -> list[BugRecord]:
        labels = _source_cfg(ctx).get("labels") or ["bug"]
        out = ctx.run_gh(["issue", "list", "--label", ",".join(labels),
                          "--json", "number,title,body,url,labels", "--state", "open"])
        items = json.loads(out or "[]")
        recs: list[BugRecord] = []
        for it in items:
            body = it.get("body") or ""
            recs.append(BugRecord(
                id=f"{self.prefix}-{it['number']}",
                source="github",
                source_ref=it.get("url", ""),
                title=it.get("title", ""),
                severity=_severity(it.get("labels", [])),
                area=classify_area(body, ctx.config.frontend_keywords),
                status=Status.OPEN,
                fetched_at="",                       # stamped by the engine on write
                description=body,
            ))
        return recs
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_adapters_github.py -q`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/adapters/github_issues.py tests/test_adapters_github.py
git commit -m "feat(adapters): GitHub Issues adapter (gh issue list, severity+area mapping)"
```

---

## Task 7: Fetch engine with status preservation (`fetch.py`) — data-integrity core

**Files:**
- Create: `src/autofixbug/fetch.py`, `tests/test_fetch.py`, `tests/conftest.py`

**Interfaces:**
- Consumes: `Config` (Task 3); `write_bug`, `read_bug`, `iter_bug_dirs` (Task 4); `resolve_adapter`, `AdapterCtx` (Task 5); `BugRecord`, `Status` (Task 2).
- Produces: `fetch_bugs(root, config, source_filter=None, run_gh=None) -> dict` with keys `new`, `refreshed`, `preserved`, `errors`.
- **Status-preservation invariant (the core of this task):**
  - bug dir missing → write `bug.md`+`meta.yml` with `status=OPEN`, `attempts=0` → counts `new`.
  - exists & existing `status==OPEN` → rewrite `bug.md` + refresh scalar fields, **preserve** `attempts`/`fixed_pr`/`skip_reason` → counts `refreshed`.
  - exists & existing `status!=OPEN` → **do not touch** → counts `preserved`.
- Each source runs in try/except; a failure appends to `errors` and does not abort the others.
- `run_gh` defaults to a real `gh` invocation; tests inject a fake.

- [ ] **Step 1: Write the failing test**

`tests/conftest.py`:
```python
from pathlib import Path
from autofixbug.adapters.base import AdapterCtx, register
from autofixbug.config import Config
from autofixbug.model import BugRecord, Status


class DummyAdapter:
    """Test adapter returning canned records (also exercises the pluggable seam)."""
    name = "dummy"
    prefix = "ZZ"
    records: list[BugRecord] = []
    def fetch(self, ctx):
        from dataclasses import replace
        return list(DummyAdapter.records)


def make_project(tmp_path) -> tuple[Path, Config]:
    (tmp_path / ".autofixbug").mkdir()
    (tmp_path / ".autofixbug" / "config.yml").write_text(
        "project: {name: T, language: any}\n"
        "fetch:\n  sources:\n    - {name: dummy, adapter: dummy, enabled: true}\n")
    register(DummyAdapter())
    return tmp_path, Config(raw={}, root=tmp_path)


def rec(**over):
    base = dict(id="ZZ-1", source="dummy", source_ref="x", title="t", severity="low",
                area="unknown", status=Status.OPEN, fetched_at="2026-07-23T00:00:00Z",
                description="d")
    base.update(over)
    return BugRecord(**base)
```

`tests/test_fetch.py`:
```python
from dataclasses import replace
import autofixbug.conftest_helpers  # see note below — or inline as shown
from autofixbug.fetch import fetch_bugs
from autofixbug.io import write_bug, read_bug
from autofixbug.model import Status
import autofixbug.tests_conftest as _cf  # placeholder import path; see Step 3 note
```

> The import line above is illustrative; the real test uses the pytest `conftest.py` fixtures directly. Use this concrete version instead:

`tests/test_fetch.py` (final):
```python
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
```

> **Import note:** pytest adds the test file's directory to `sys.path` (rootdir import mode), so `from conftest import ...` resolves to `tests/conftest.py`. If your pytest config uses `importmode=importlib`, change the import to `from .conftest import ...` or move helpers into a `tests/_helpers.py` and import that. Keep one style and use it consistently.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_fetch.py -q`
Expected: FAIL — `ModuleNotFoundError: autofixbug.fetch`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/fetch.py`:
```python
from __future__ import annotations
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from .adapters import base as _base  # noqa: F401  (ensure adapters registered)
from .adapters.base import AdapterCtx, resolve_adapter
from .config import Config
from .io import read_bug, write_bug
from .model import BugRecord, Status


def _default_run_gh(args: list[str]) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"gh failed: {proc.stderr.strip() or proc.returncode}")
    return proc.stdout


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_bugs(root: Path, config: Config, source_filter: str | None = None,
               run_gh=None) -> dict:
    run_gh = run_gh or _default_run_gh
    bugs_dir = root / "bugs"
    bugs_dir.mkdir(parents=True, exist_ok=True)
    summary = {"new": 0, "refreshed": 0, "preserved": 0, "errors": []}

    for src in config.sources:
        if source_filter and src.get("name") != source_filter:
            continue
        if not src.get("enabled", True):
            continue
        adapter = resolve_adapter(src.get("adapter", ""))
        if adapter is None:
            summary["errors"].append(f"unknown adapter: {src.get('adapter')}")
            continue
        ctx = AdapterCtx(config, run_gh)
        try:
            records = adapter.fetch(ctx)
        except Exception as e:  # one source failing must not abort the others
            summary["errors"].append(f"{src.get('name')}: {e}")
            continue

        for rec in records:
            bug_dir = bugs_dir / rec.id
            if (bug_dir / "meta.yml").exists():
                existing = read_bug(bug_dir)
                if existing.status != Status.OPEN:
                    summary["preserved"] += 1
                    continue
                # refresh: keep lifecycle fields, refresh scalars + content
                stamped = replace(rec, fetched_at=_now(), status=Status.OPEN,
                                  attempts=existing.attempts, fixed_pr=existing.fixed_pr,
                                  skip_reason=existing.skip_reason)
                write_bug(bug_dir, stamped)
                summary["refreshed"] += 1
            else:
                stamped = replace(rec, fetched_at=_now(), status=Status.OPEN, attempts=0)
                write_bug(bug_dir, stamped)
                summary["new"] += 1
    return summary
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_fetch.py -q`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/fetch.py tests/test_fetch.py tests/conftest.py
git commit -m "feat(fetch): adapter dispatch + status-preserving write (data-integrity core)"
```

---

## Task 8: Verifier registry + `BuildTestVerifier` (`verify.py`)

**Files:**
- Create: `src/autofixbug/verify.py`, `tests/test_verify.py`

**Interfaces:**
- Produces: `VerifyResult(passed, output)`; `Verifier` Protocol + `register_verifier`/`resolve_verifier`; registered `BuildTestVerifier` (`name="build_test"`); `run_verify(config) -> bool` (CLI convenience).
- `BuildTestVerifier.verify(ctx)` runs `config.build_cmd` then `config.test_cmd` via `subprocess.run(shell=True, cwd=config.root)`; an unset command is treated as a skipped step (passes). Returns `passed=False` with captured output on the first failure.

- [ ] **Step 1: Write the failing test**

`tests/test_verify.py`:
```python
from pathlib import Path
from autofixbug.config import Config
from autofixbug.verify import run_verify, resolve_verifier, VerifyResult, BuildTestVerifier

def test_run_verify_pass(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "true", "test_cmd": "true"}}, root=tmp_path)
    assert run_verify(cfg) is True

def test_run_verify_fail_on_build(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "false", "test_cmd": "true"}}, root=tmp_path)
    assert run_verify(cfg) is False

def test_run_verify_fail_on_test(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "true", "test_cmd": "false"}}, root=tmp_path)
    assert run_verify(cfg) is False

def test_run_verify_skips_unset(tmp_path):
    cfg = Config(raw={"project": {}}, root=tmp_path)
    assert run_verify(cfg) is True

def test_buildtest_verifier_registered_with_output():
    v = resolve_verifier("build_test")
    assert isinstance(v, BuildTestVerifier)
    res = VerifyResult(passed=True, output="ok")
    assert res.passed is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_verify.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/verify.py`:
```python
from __future__ import annotations
import subprocess
from dataclasses import dataclass
from typing import Protocol, Optional, TYPE_CHECKING
if TYPE_CHECKING:
    from .config import Config


@dataclass
class VerifyResult:
    passed: bool
    output: str


class Verifier(Protocol):
    name: str
    def verify(self, ctx) -> VerifyResult: ...


_REGISTRY: dict[str, Verifier] = {}


def register_verifier(v: Verifier) -> Verifier:
    _REGISTRY[v.name] = v
    return v


def resolve_verifier(name: str) -> Optional[Verifier]:
    return _REGISTRY.get(name)


class _Ctx:
    def __init__(self, config):
        self.config = config


@register_verifier
class BuildTestVerifier:
    name = "build_test"

    def verify(self, ctx) -> VerifyResult:
        config = ctx.config
        out: list[str] = []
        for cmd in (config.build_cmd, config.test_cmd):
            if not cmd:
                continue
            proc = subprocess.run(cmd, cwd=config.root, shell=True,
                                  capture_output=True, text=True)
            out.append(f"$ {cmd}\n{proc.stdout}{proc.stderr}")
            if proc.returncode != 0:
                return VerifyResult(passed=False, output="\n".join(out))
        return VerifyResult(passed=True, output="\n".join(out))


# SECURITY: build_cmd/test_cmd are run through a shell because build/test commands
# legitimately need shell features (&&, env vars, pipes). This is safe ONLY because
# the command source is the project's own committed .autofixbug/config.yml — a
# trusted, reviewed artifact (same trust level as a Makefile target). It must NEVER
# be fed untrusted/external input.
def run_verify(config) -> bool:
    v = resolve_verifier("build_test") or BuildTestVerifier()
    return v.verify(_Ctx(config)).passed
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_verify.py -q`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/verify.py tests/test_verify.py
git commit -m "feat(verify): Verifier registry + BuildTestVerifier gate"
```

---

## Task 9: Triage ranking + report (`triage.py`)

**Files:**
- Create: `src/autofixbug/triage.py`, `tests/test_triage.py`

**Interfaces:**
- Consumes: `BugRecord`, `Status` (Task 2); `Config` (Task 3).
- Produces: `auto_fixable(bug, config) -> bool`; `rank(bugs, config) -> list[BugRecord]` (status `OPEN` only, sorted by `severity_order` index, then `fetched_at` ascending, then `id`); `triage_report(bugs, config) -> str` (a human/CI-log table including a `fixable` column so frontend bugs are visibly skipped, not hidden).

- [ ] **Step 1: Write the failing test**

`tests/test_triage.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_triage.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/triage.py`:
```python
from __future__ import annotations
from .config import Config
from .model import BugRecord, Status


def auto_fixable(bug: BugRecord, config: Config) -> bool:
    return bug.area != "frontend"


def rank(bugs: list[BugRecord], config: Config) -> list[BugRecord]:
    order = {s: i for i, s in enumerate(config.severity_order)}

    def sev_key(b: BugRecord) -> int:
        return order.get(b.severity, len(order))

    open_only = [b for b in bugs if b.status is Status.OPEN]
    return sorted(open_only, key=lambda b: (sev_key(b), b.fetched_at, b.id))


def triage_report(bugs: list[BugRecord], config: Config) -> str:
    rows = ["id\tseverity\tarea\tstatus\tfixable"]
    for b in sorted(bugs, key=lambda b: b.id):
        fixable = "yes" if (b.status is Status.OPEN and auto_fixable(b, config)) else "no"
        rows.append(f"{b.id}\t{b.severity}\t{b.area}\t{b.status.value}\t{fixable}")
    return "\n".join(rows) + "\n"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_triage.py -q`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/triage.py tests/test_triage.py
git commit -m "feat(triage): auto_fixable, rank (severity/fetched/id), report"
```

---

## Task 10: `next` selection (`next.py`)

**Files:**
- Create: `src/autofixbug/next.py`, `tests/test_next.py`

**Interfaces:**
- Consumes: `iter_bug_dirs`, `read_bug` (Task 4); `auto_fixable`, `rank` (Task 9); `Config`, `BugRecord`.
- Produces: `pick_next(bugs_dir, config) -> BugRecord | None` — reads all bugs, filters to `OPEN` + `auto_fixable`, returns the head of `rank`, or `None`.

- [ ] **Step 1: Write the failing test**

`tests/test_next.py`:
```python
from pathlib import Path
from autofixbug.config import Config
from autofixbug.io import write_bug
from autofixbug.model import BugRecord, Status
from autofixbug.next import pick_next

def _rec(**over):
    base = dict(id="GH-1", source="s", source_ref="x", title="t", severity="medium",
                area="unknown", status=Status.OPEN, fetched_at="2026-01-01", description="d")
    base.update(over)
    return BugRecord(**base)

def _cfg(root):
    return Config(raw={}, root=root)

def test_picks_highest_severity_open_fixable(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", severity="low"))
    write_bug(bugs / "GH-2", _rec(id="GH-2", severity="critical"))
    head = pick_next(bugs, _cfg(tmp_path))
    assert head is not None and head.id == "GH-2"

def test_returns_none_when_nothing_fixable(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", area="frontend"))  # not fixable
    assert pick_next(bugs, _cfg(tmp_path)) is None

def test_skips_in_progress_and_skipped(tmp_path):
    bugs = tmp_path / "bugs"
    write_bug(bugs / "GH-1", _rec(id="GH-1", status=Status.IN_PROGRESS))
    write_bug(bugs / "GH-2", _rec(id="GH-2", status=Status.SKIPPED))
    assert pick_next(bugs, _cfg(tmp_path)) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_next.py -q`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/next.py`:
```python
from __future__ import annotations
from pathlib import Path
from typing import Optional

from .config import Config
from .io import iter_bug_dirs, read_bug
from .model import BugRecord, Status
from .triage import auto_fixable, rank


def pick_next(bugs_dir: Path, config: Config) -> Optional[BugRecord]:
    bugs = [read_bug(d) for d in iter_bug_dirs(bugs_dir)]
    candidates = [b for b in bugs if b.status is Status.OPEN and auto_fixable(b, config)]
    ranked = rank(candidates, config)
    return ranked[0] if ranked else None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_next.py -q`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/next.py tests/test_next.py
git commit -m "feat(next): pick_next selects open+fixable head"
```

---

## Task 11: CLI — `fetch`, `triage`, `next`, `verify`

**Files:**
- Modify: `src/autofixbug/cli.py`; create `tests/test_cli.py`

**Interfaces:**
- `main(["fetch","--project",p])` → `fetch_bugs`, print summary, return 0 if no errors else 1.
- `main(["triage","--project",p])` → read all bugs, print `triage_report`, return 0.
- `main(["next","--project",p])` → `pick_next`; print head as key/value lines (incl. `branch: autofixbug/<id>`); return 0, or 1 if none.
- `main(["verify","--project",p])` → `run_verify`; return 0 if pass else 1.
- `--project` defaults to `.` for each subcommand.

- [ ] **Step 1: Write the failing test**

`tests/test_cli.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cli.py -q`
Expected: FAIL — subcommands missing.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/cli.py` (replace contents):
```python
from __future__ import annotations
import argparse
import sys
from pathlib import Path

from .config import load_config
from .fetch import fetch_bugs
from .io import iter_bug_dirs, read_bug
from .next import pick_next
from .triage import triage_report
from .verify import run_verify


def _cmd_fetch(args) -> int:
    cfg = load_config(Path(args.project))
    summary = fetch_bugs(Path(args.project), cfg)
    print(f"fetch: new={summary['new']} refreshed={summary['refreshed']} "
          f"preserved={summary['preserved']} errors={len(summary['errors'])}")
    for e in summary["errors"]:
        print(f"  ! {e}")
    return 1 if summary["errors"] else 0


def _cmd_triage(args) -> int:
    cfg = load_config(Path(args.project))
    bugs = [read_bug(d) for d in iter_bug_dirs(Path(args.project) / "bugs")]
    print(triage_report(bugs, cfg), end="")
    return 0


def _cmd_next(args) -> int:
    cfg = load_config(Path(args.project))
    head = pick_next(Path(args.project) / "bugs", cfg)
    if head is None:
        return 1
    print(f"id: {head.id}\n"
          f"title: {head.title}\n"
          f"severity: {head.severity}\n"
          f"area: {head.area}\n"
          f"bug_md: {Path(args.project) / 'bugs' / head.id / 'bug.md'}\n"
          f"branch: autofixbug/{head.id}")
    return 0


def _cmd_verify(args) -> int:
    cfg = load_config(Path(args.project))
    ok = run_verify(cfg)
    print("verify: PASS" if ok else "verify: FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="autofixbug")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("fetch", _cmd_fetch), ("triage", _cmd_triage),
                     ("next", _cmd_next), ("verify", _cmd_verify)):
        sp = sub.add_parser(name)
        sp.add_argument("--project", default=".")
        sp.set_defaults(fn=fn)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_cli.py -q`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/cli.py tests/test_cli.py
git commit -m "feat(cli): fetch/triage/next/verify subcommands"
```

---

## Task 12: `init` scaffolding + templates (incl. skill + CI)

**Files:**
- Create: `src/autofixbug/languages.py`, `src/autofixbug/init_project.py`, `templates/config.yml`, `templates/skill/autofixbug/SKILL.md`, `templates/ci/autofixbug-fetch.yml`; modify `src/autofixbug/cli.py`; create `tests/test_init.py`

**Interfaces:**
- `detect_language(root)`: `"python"` if `pyproject.toml`/`setup.py`/`*.py`, `"cpp"` if `CMakeLists.txt`/`*.cpp`/`*.h`, `"multi"` if both, else `"any"`.
- `scaffold(project_root, language=None) -> Path`: creates `<root>/.autofixbug/config.yml` (from template, language + build/test filled), empty `<root>/bugs/.gitkeep`, `<root>/.claude/skills/autofixbug/SKILL.md`, `<root>/.github/workflows/autofixbug-fetch.yml`. Idempotent — never overwrites an existing `config.yml`. Returns the `.autofixbug` path.
- `main(["init","--project",p])` calls `scaffold`, returns 0.

- [ ] **Step 1: Write the failing test**

`tests/test_init.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_init.py -q`
Expected: FAIL — modules missing.

- [ ] **Step 3: Write minimal implementation**

`src/autofixbug/languages.py`:
```python
from __future__ import annotations
from pathlib import Path


def detect_language(root: Path) -> str:
    cpp = any(root.glob("CMakeLists.txt")) or any(root.glob("*.cpp")) or any(root.glob("*.h"))
    py = (root / "pyproject.toml").exists() or (root / "setup.py").exists() or any(root.glob("*.py"))
    if cpp and py:
        return "multi"
    if cpp:
        return "cpp"
    if py:
        return "python"
    return "any"
```

`src/autofixbug/init_project.py`:
```python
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
```

`templates/config.yml`:
```yaml
project:
  name: CHANGE_ME
  language: any
  build_cmd: ''
  test_cmd: ''
fetch:
  sources:
    - { name: github, adapter: github_issues, enabled: true, labels: [bug, autofix] }
verify:
  adapter: build_test
  require_repro_test: false
run:
  pr_cap_per_run: 3
  verify_retries: 2
triage:
  severity_order: [critical, high, medium, low]
  frontend_keywords: [ui, click, button, layout, render, css, visual, responsive]
```

`templates/skill/autofixbug/SKILL.md`:
```markdown
---
name: autofixbug
description: Semi-autonomous bug-fix loop. Reads the head open bug from bugs/, fixes it, verifies via build+test, opens an atomic PR that closes the source issue, writes back meta.yml, and repeats up to the PR cap. Frontend/UI bugs and unverifiable bugs are skipped, not auto-fixed.
---

# /autofixbug — bug-fix loop

Run this when the user types `/autofixbug`. It drives the deterministic `autofixbug`
engine and performs the verified fixes. The engine has no LLM; this skill is the only
LLM step, and the only thing that advances `meta.yml` status.

## Loop
1. `autofixbug next --project .` — read the head item (id/title/bug_md/branch). If it
   exits non-zero, there is nothing to do → stop and report.
2. Read the printed `bug_md` to understand the bug.
3. (If `.autofixbug/config.yml` `verify.require_repro_test` is true AND the repro steps
   are clear) write a failing test that reproduces the bug.
4. Run a baseline `autofixbug verify --project .`. If it FAILS before any edit, the repo
   is already broken → set `meta.yml` `status: skipped`, `skip_reason: baseline_broken`,
   report "fix build/test first", and move to the next bug.
5. Set `meta.yml` `status: in_progress` (claim it).
6. Edit code to fix the bug — one focused slice (no large multi-file rewrites).
7. `autofixbug verify --project .` — must pass.
   - On pass → go to step 8.
   - On fail → increment `meta.yml` `attempts`. If `attempts < run.verify_retries`
     (default 2), re-edit and re-verify. On consecutive failure → set
     `status: skipped`, `skip_reason: verify_failed`, discard uncommitted changes
     (`git restore .`), report, move on. NEVER open a PR on a failing verify.
8. On pass: `git checkout -b autofixbug/<id>` → stage → commit (message states WHAT
   changed and WHY) → push → `gh pr create --body "Closes <source_ref>"` → record the
   PR url in `meta.yml` `fixed_pr`, set `status: fixed`. Switch back to the base branch
   so the tree is clean for the next bug.
9. Pick the next bug from a DIFFERENT file/area than any open PR (avoid branch
   conflicts). Loop until `run.pr_cap_per_run` PRs opened (default 3) or `next` is empty.
10. Report: PRs opened (with links), skipped (bucketed by skip_reason), deferred, and
    whether the PR cap was hit.

## Hard rules
- Never merge PRs. Never hand-edit `bug.md`. Only this skill writes `meta.yml` status
  fields (the one exception: a human resetting a stuck `in_progress`).
- Every bug starts from a clean working tree; a skipped/failed bug never pollutes the next.
- One focused slice per bug. Every change gated by `verify`.
- If a bug needs too large a change, set `status: skipped`, `skip_reason: too_complex`
  rather than a risky large PR.
```

`templates/ci/autofixbug-fetch.yml`:
```yaml
name: autofixbug-fetch
on:
  schedule: [{cron: "0 3 * * 1"}]
  workflow_dispatch: {}
permissions:
  contents: write
jobs:
  fetch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install "autofixbug @ git+https://github.com/CHANGE_ME/autofixbug.git@main"
      - run: autofixbug fetch --project .
      - run: autofixbug triage --project .
      - name: commit refreshed bugs
        run: |
          git config user.name autofixbug-bot
          git config user.email bot@autofixbug
          git add bugs
          git commit -m "autofixbug: scheduled fetch" && git push || true
```

Register in `cli.py` — add the import + handler and a `("init", _cmd_init)` subparser entry:
```python
from .init_project import scaffold

def _cmd_init(args) -> int:
    scaffold(Path(args.project))
    print("init: scaffolded .autofixbug/ + skill + CI + bugs/")
    return 0
```
In `main`, add `("init", _cmd_init)` to the subcommand loop.

- [ ] **Step 4: Run test to verify it passes + full suite**

Run:
```bash
python -m pytest tests/test_init.py -q
python -m pytest -q
```
Expected: init tests PASS; full suite green.

- [ ] **Step 5: Commit**

```bash
git add src/autofixbug/languages.py src/autofixbug/init_project.py src/autofixbug/cli.py templates tests/test_init.py
git commit -m "feat(cli): init scaffolds .autofixbug/ + skill + CI from templates"
```

---

## Task 13: Integration test + README + fixture

**Files:**
- Create: `tests/fixtures/buggy-project/` (mini python project), `tests/test_integration.py`; replace `README.md`

**Goal:** prove end-to-end that `init → fetch(dummy) → triage → next → verify` works on a real tmp+git project, and that the engine's contracts hold together.

- [ ] **Step 1: Write the failing test**

`tests/test_integration.py`:
```python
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
```

`tests/fixtures/buggy-project/pyproject.toml`:
```toml
[project]
name = "buggy"
version = "0.1.0"
requires-python = ">=3.10"
```
`tests/fixtures/buggy-project/src/buggy/math.py`:
```python
def add(a, b):
    return a - b  # BUG: should be a + b
```
`tests/fixtures/buggy-project/tests/test_math.py`:
```python
from buggy.math import add

def test_add():
    assert add(2, 3) == 5  # FAILS until the bug is fixed
```
`tests/fixtures/buggy-project/.autofixbug/config.yml`:
```yaml
project: {name: buggy, language: python, build_cmd: 'pip install -e .', test_cmd: 'pytest -q'}
fetch:
  sources:
    - { name: github, adapter: github_issues, enabled: true, labels: [bug] }
verify: { adapter: build_test, require_repro_test: false }
run: { pr_cap_per_run: 3, verify_retries: 2 }
triage: { severity_order: [critical, high, medium, low], frontend_keywords: [ui, click, button] }
```

> The fixture is the manual skill acceptance harness (spec §7.D): after the engine is
> built, run `/autofixbug` against a `bugs/ZZ-1/` describing "add() returns the wrong
> result" and confirm the loop flips the test green and opens a PR. It is not asserted
> in automated CI (LLM step).

`README.md` (replace the stub):
```markdown
# autofixbug

A reusable, deterministic bug-fetch engine. It pulls bug descriptions from sources
(v1: GitHub Issues) into a project's `bugs/<id>/` contract, ranks them, and feeds a
`/autofixbug` AI loop that opens verified, atomic PRs. The engine itself contains no
LLLM; a CI workflow refreshes `bugs/` on a schedule for free.

## Quick start (as a dev tool in any project)
```bash
pip install -e .
cd /path/to/your/project
autofixbug init                 # scaffolds .autofixbug/ + the /autofixbug skill + scheduled CI
autofixbug fetch && autofixbug triage
autofixbug next                 # the AI loop starts from here
```
## Commands
- `autofixbug init` — scaffold `.autofixbug/` (detects language, writes config + skill + CI).
- `autofixbug fetch` — pull enabled sources → `bugs/<id>/` (preserves non-open status).
- `autofixbug triage` — rank bugs + mark fixable/skip → printed report.
- `autofixbug next` — print the head open+fixable bug for the AI to action.
- `autofixbug verify` — run `build_cmd` + `test_cmd` (the PR gate).

## Design
See `docs/superpowers/specs/2026-07-23-autofixbug-design.md` and
`docs/superpowers/plans/2026-07-23-autofixbug.md`.
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_integration.py -q`
Expected: FAIL — until the chain is wired (passes once Tasks 1–12 are in place).

- [ ] **Step 3: Create fixtures + README** (contents above).

- [ ] **Step 4: Run test to verify it passes + full suite**

Run:
```bash
python -m pytest tests/test_integration.py -q
python -m pytest -q
```
Expected: integration PASS; full suite green.

- [ ] **Step 5: Commit**

```bash
git add tests/fixtures tests/test_integration.py README.md
git commit -m "test: integration chain + buggy-project fixture; replace README"
```

---

## Self-Review (run after writing — results recorded here)

**1. Spec coverage:**
- Two-layer split (engine + per-project `.autofixbug/`) → Tasks 1–13 (engine), `init` (Task 12) produces the per-project side. ✓
- `bugs/<id>/{bug.md, meta.yml}` contract → io.py (Task 4), written by fetch (Task 7). ✓
- Two pluggable seams (fetch adapters, verifiers) → adapters/base.py (Task 5) + github_issues.py (Task 6); verify.py registry (Task 8). Dummy adapter in conftest + test_integration proves the seam. ✓
- `fetch` status-preservation invariant (new=open; open refresh preserves attempts; non-open untouched) → Task 7 (4 tests). ✓
- Field ownership (fetch writes scalars/initial-open; skill advances status) → Task 7 + SKILL.md (Task 12). ✓
- 5 deterministic CLI commands (init/fetch/triage/next/verify) → Tasks 11 (fetch/triage/next/verify) + 12 (init). ✓
- Verification gate (build+test) → verify.py (Task 8). ✓
- Triage ranking (severity/fetched/id) + frontend excluded-but-stays-open → triage.py (Task 9). ✓
- `next` open+fixable head, exit≠0 when empty, skips in_progress → next.py (Task 10). ✓
- Scheduled CI (fetch+triage only, no LLM) + `workflow_dispatch` + `contents: write` → Task 12 template. ✓
- `/autofixbug` skill (baseline verify, attempts/retries, skip_reasons, clean-tree invariant, PR cap) → SKILL.md (Task 12). ✓
- Area heuristic + severity default `medium` → classify_area (Task 2), github adapter (Task 6). ✓
- Bug prefixes GH-/YX-/OCT- → github `GH` (Task 6); others future (spec §9). ✓
- Testing strategy (unit + integration, no network/LLM) → tasks 1–13; buggy-project fixture = manual skill acceptance (Task 13). ✓

**2. Placeholder scan:** none. Task 5's stub `github_issues.py` is a deliberate transient replaced in Task 6 (its own test doesn't depend on it); the README/CI template `CHANGE_ME`/github URL are intentional scaffold placeholders for the user to fill (same pattern as codehealth), not plan gaps.

**3. Type consistency:** `BugRecord` field names (id/source/source_ref/title/severity/area/status/fetched_at/description/steps/expected/actual/fixed_pr/skip_reason/attempts) used consistently across Tasks 2,4,6,7,9,10. `Status` enum + `from_str` consistent (Tasks 2,4,7,9,10). `Config` property names (sources/build_cmd/test_cmd/verify_adapter/require_repro_test/pr_cap_per_run/verify_retries/severity_order/frontend_keywords) consistent (Tasks 3,6,8,9,12). `AdapterCtx(config, run_gh)` consistent (Tasks 5,6,7). `fetch_bugs(root, config, source_filter, run_gh)` consistent (Tasks 7,11). `pick_next(bugs_dir, config)` consistent (Tasks 10,11). `run_verify(config)` consistent (Tasks 8,11). `scaffold(project_root, language)` consistent (Tasks 12). conftest helpers (`make_project`, `rec`, `DummyAdapter`) used consistently by Tasks 7,11,13. ✓

No gaps found; no inline fixes required.

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-23-autofixbug.md`. Two execution options:

**1. Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints.

**Which approach?**
