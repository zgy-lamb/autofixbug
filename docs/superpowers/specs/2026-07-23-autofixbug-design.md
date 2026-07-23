# autofixbug — Design Spec

- **Date:** 2026-07-23
- **Status:** Approved (brainstormed)
- **Reference project:** `/home/mslam/codehealth` (the engine+skill+CI pattern this mirrors)

## 1. Overview

`autofixbug` is a reusable, deterministic bug-fetching engine paired with an AI
fix loop (`/autofixbug` skill) that opens verified, atomic PRs.

It pulls bug descriptions from multiple sources (v1: GitHub Issues; later: 阿里云效,
Octane), normalizes them into the target repo's `bugs/<id>/` directory, ranks
them, and feeds the AI loop. The engine contains no LLM.

### Goals

- Pull bugs from multiple sources into one normalized `bugs/` contract.
- Refresh that contract on a schedule (GitHub Actions) with **zero LLM cost**.
- Drive an AI fix loop (manual, via Claude Code skill) that fixes one bug per
  verified PR.
- Be reusable across repos via a single `autofixbug init` scaffold.

### Non-goals (v1)

- The other two fetch adapters (云效, Octane) — only the pluggable interface +
  GitHub Issues ship in v1.
- A browser sandbox for frontend/UI bug verification — only the build+test
  verifier ships; frontend-only-verifiable bugs are skipped, not auto-fixed.
- Running the AI loop inside CI — the schedule only fetches.
- Syncing upstream issue closure into local status.

## 2. Decisions summary

| # | Decision | Choice |
|---|----------|--------|
| 1 | Bug source | Multiple → normalized into target repo `bugs/<id>/` |
| 2 | Run model | **Semi-auto (B):** CI scheduled fetch only (no LLM); AI fix+PR via local `/autofixbug` skill |
| 3 | Bug dir format | `bug.md` + `meta.yml`; `status: open\|in_progress\|fixed\|skipped`; prefixes `GH-`/`YX-`/`OCT-`; skill writes back `meta.yml`; CI never overwrites non-`open` |
| 4 | Form / scope | Reusable tool (`init` scaffolds target repo); v1 = GitHub Issues adapter only, pluggable interface |
| 5 | Verification | **(C):** hard gate = existing build+test must not break; optional repro test as a bonus |
| 6 | Sandbox / verifier | **(i):** verification is pluggable; v1 = build+test verifier; frontend bugs skipped; sandbox is a future verifier adapter, not a skill sub-mode |

### Chosen architecture: Approach A — thin engine + smart skill

A Python CLI `autofixbug` (no LLM) provides deterministic commands; the skill
drives the loop; CI refreshes state on a schedule. (Approaches B "minimal engine"
and C "engine orchestrates the AI" were rejected: B sacrifices testability and
CI value; C is over-engineered and conflicts with the semi-auto run model.)

## 3. Architecture

Three layers + one contract artifact.

```
┌─ Tool repo (autofixbug/) ──────────────────────────────────────┐
│  pip-installable, reusable                                     │
│  src/autofixbug/  ← deterministic CLI engine (no LLM)          │
│  templates/       ← skill + CI + config templates              │
│  tests/           ← unit + integration tests                   │
└────────────────────────────────────────────────────────────────┘
              │ autofixbug init (scaffolds any target repo)
              ▼
┌─ Target repo (any project with build/test) ────────────────────┐
│  .autofixbug/config.yml              engine config              │
│  bugs/<id>/{bug.md, meta.yml}        ← contract: all sources    │
│  .claude/skills/autofixbug/SKILL.md  ← AI fix loop              │
│  .github/workflows/autofixbug-fetch.yml  ← scheduled fetch CI   │
└────────────────────────────────────────────────────────────────┘
```

**Layer responsibilities:**

1. **Deterministic engine `autofixbug` (Python CLI, no LLM)** — fetch sources,
   normalize to `bugs/`, rank/tag, print head, run build+test. All testable
   logic lives here.
2. **AI skill `/autofixbug` (SKILL.md)** — drives the fix loop: read head bug →
   edit → `verify` → open PR → write back `meta.yml`. The LLM lives only here.
3. **CI workflow** — `schedule` + `workflow_dispatch`; runs **only**
   `fetch`+`triage`, commits `bugs/` state back. Never touches the LLM.

**Two pluggable seams (spanning the engine):**

- **Fetch adapters** — a registry. v1 = `GitHubIssuesAdapter` (label filter,
  field mapping). 云效/Octane added later by registering one adapter each.
- **Verifiers** — a registry. v1 = `BuildTestVerifier` (runs config's
  `build_cmd`+`test_cmd`). A browser sandbox is a future verifier.

**Core contract — `bugs/<id>/`** is the single sink for all sources and the only
thing the skill reads. Source diversity is absorbed by the fetch layer; the skill
is fully source-decoupled (same principle as codehealth's `FINDINGS.md`).

## 4. Components & interfaces

### CLI commands (`src/autofixbug/`)

| Command | Responsibility | Key semantics |
|---------|----------------|---------------|
| `init [--language]` | Scaffold target repo: `.autofixbug/config.yml` + skill + CI + empty `bugs/` | Idempotent; never overwrites existing config |
| `fetch [--source <name>]` | Run enabled adapters → normalize into `bugs/<id>/` | **Bugs with status≠open are never overwritten** (preserve progress); only new/`open` refreshed |
| `triage` | Scan all `meta.yml`, rank + tag fixable/skip, print report | Read-only diagnostic (for humans + CI log) |
| `next` | Print head: highest-ranked `open`+`auto_fixable` bug | exit≠0 when nothing pickable (skill stops on this) |
| `verify` | Run `BuildTestVerifier`: `build_cmd` then `test_cmd` | exit 0 iff both pass = the hard gate |

`triage` and `next` share one ranking function (`triage` prints the full table,
`next` returns `[0]`) so the report and actual selection never diverge.

### Config `.autofixbug/config.yml`

```yaml
project:
  name: CHANGE_ME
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
  pr_cap_per_run: 3
  verify_retries: 2
triage:
  severity_order: [critical, high, medium, low]
  frontend_keywords: [ui, click, button, layout, render, css, visual, responsive]
```

### Bug contract

`bugs/GH-123/bug.md` (human + AI readable):

```markdown
# GH-123: <title>
## Source
- origin: github | url: <issue link> | fetched_at: <iso>
## Description
## Steps to reproduce
## Expected
## Actual
```

Sections the adapter can't populate are omitted; the skill reads whatever is
present.

`bugs/GH-123/meta.yml` (machine-readable, written back by skill):

```yaml
id: GH-123
source: github
source_ref: https://github.com/owner/repo/issues/123
title: <title>
severity: medium          # mapped from a severity GH label if present, else defaults to `medium`
area: unknown             # backend | frontend | unknown (keyword heuristic)
status: open              # open | in_progress | fixed | skipped
fetched_at: 2026-07-23T10:00:00Z
fixed_pr: null            # set when status=fixed
skip_reason: null         # set when status=skipped
attempts: 0               # incremented by skill on failed verify
```

### Fetch adapter interface (pluggable seam)

```python
class FetchAdapter(Protocol):
    name: str        # "github_issues"
    prefix: str      # "GH"
    def fetch(self, ctx) -> list[BugRecord]: ...
```

The adapter **only** produces `BugRecord` (normalized internal model: id, title,
body, steps, expected, actual, severity, source_ref). The **engine** uniformly
handles file writing + status preservation. Source parsing and disk layout are
fully decoupled. `GitHubIssuesAdapter` uses `gh issue list --label <labels>
--json` and maps fields.

### Verifier interface (pluggable seam)

```python
class Verifier(Protocol):
    name: str        # "build_test"
    def verify(self, ctx) -> VerifyResult: ...   # {passed: bool, output: str}
```

`BuildTestVerifier` runs `build_cmd`→`test_cmd` via subprocess, returns `passed`.

### Triage ranking + fixability

- Filter: `status==open` AND `auto_fixable`.
- Sort: severity (per config order) → `fetched_at` ascending (oldest first) → id.
- Fixability: `area==frontend` → not fixable (`skip_reason` informational,
  `needs-browser-sandbox`); `backend`/`unknown` → fixable (`unknown` lets verify
  be the backstop).
- `area` is a keyword-heuristic guess written by fetch; humans may override it.
  `auto_fixable` is derived on the fly (`area != frontend`), not stored.

### Skill `/autofixbug` loop (SKILL.md)

1. `autofixbug next` → head bug (stop if none).
2. Read `bug.md`, understand the bug.
3. (If `require_repro_test` and repro steps are clear) write a failing repro test.
4. Edit code (one focused slice).
5. `autofixbug verify`: pass → continue; fail → `attempts++` in `meta.yml`,
   retry up to `verify_retries`; on consecutive failure → `status: skipped`,
   `skip_reason: verify_failed`, move on.
6. On pass: `git checkout -b autofixbug/<id>` → stage → commit (message states
   what + why) → push → `gh pr create --body "Closes #<issue>"` → record
   `fixed_pr`, set `status: fixed`.
7. Pick the next bug from a **different file/area** than open PRs; loop until
   `pr_cap_per_run` or none left.
8. Report: PRs opened (with links), skipped, deferred.

**Hard rules** (mirroring codehealth): never merge PRs; never hand-edit
`bug.md`; only the skill writes `meta.yml` status fields; every edit gated by
`verify`.

## 5. Data flow & state machine

### ① Fetch flow (CI scheduled / local `fetch`, no LLM)

```
CI cron (or dispatch) → checkout → install autofixbug → autofixbug fetch
                                                                │
  each enabled adapter → adapter.fetch() → [BugRecord, ...]    │
                                                                ▼
  for each BugRecord, write to bugs/<prefix>-<id>/:
    • dir missing            → new bug.md + meta.yml (status=open, attempts=0)
    • exists & status=open   → refresh bug.md + fetched_at/severity/area,
                               PRESERVE status/attempts/fixed_pr/skip_reason
    • exists & status!=open  → DO NOT TOUCH (preserve progress)
                                                                ▼
  autofixbug triage (prints ranked report to log) → git commit "autofixbug:
  fetched N" → push
```

`fetch` prints: N new, M refreshed, K preserved.

### ② Fix flow (skill `/autofixbug`, local)

```
autofixbug next → head bug (none → run ends)
   │
   ▼
 meta.yml: status = in_progress  (claim; prevents concurrent re-pick)
   │
 read bug.md → (optional repro test) → edit code → autofixbug verify
                                                       │
                          ┌────────────────────────────┴────────────────────┐
                      pass                                       fail (attempts++)
                       │                              attempts < verify_retries? retry edit
   git checkout -b autofixbug/<id>                              │ else (consecutive fail)
   → commit(what+why) → push                          status=skipped, skip_reason=verify_failed
   → gh pr create --body "Closes #<issue>"                       │
   → meta.yml: status=fixed, fixed_pr=<url>                      │
                       │                                          │
                       └──────────────► report ◄─────────────────┘
   │
 pick next bug of a different area, loop until pr_cap_per_run
```

### ③ Bug state machine

```
   (fetch new)                                (fetch refreshes open)
   ───────► open ◄─────────────────────────────────────┘
              │  ┌─ next picks only status==open AND area!=frontend ─┐
              │  │   (frontend bugs stay open, never enter the loop)  │
  skill claim ▼  └────────────────────────────────────────────────────┘
          in_progress
           │       └─ stuck → manual reset of meta.yml (admin exception)
   ┌──────┴────────┐
 verify pass     consecutive verify_retries failures
   ▼               ▼
 fixed         skipped (skip_reason=verify_failed)
```

`status=skipped` is **only** for "attempted and gave up." Frontend bugs are not
skipped — they stay `open` and are filtered out of `next` (they become fixable
automatically once a future browser verifier ships).

### ④ `meta.yml` field ownership (data-integrity core)

| Field | Owner | When |
|-------|-------|------|
| id/source/source_ref/title/severity/area/fetched_at | **fetch (engine/CI)** | On create; refreshed for `open` (lifecycle fields preserved) |
| status (→in_progress/fixed/skipped)/attempts/fixed_pr/skip_reason | **skill** | Advanced during the fix loop |
| status initial `open` | fetch | Only on create |

→ **fetch never moves status past `open`; the skill is the sole status advancer.**
The two never overlap, so CI (running fetch) can never clobber skill progress.
The one admin exception: a human manually resetting a stuck `in_progress`.

### v1 known simplification (future enhancement, not in v1)

`fetch` does not sync upstream issue closure (an upstream-closed bug is not
auto-marked `fixed` locally).

## 6. Error handling & edge cases

### A. Verification gate (core safety)

| Situation | Handling |
|-----------|----------|
| Baseline `verify` fails before editing (repo already broken) | Do not attempt → `status=skipped`, `skip_reason=baseline_broken`, report "fix build/test first." Avoids burning attempts on a broken baseline |
| Repro test can't be written | Not a failure — fall back to build+test-only gate (decision C); log it |
| `verify` fails after edit | `attempts++`; `attempts<verify_retries` → re-edit + re-verify; on consecutive `verify_retries` failures → `status=skipped`, `skip_reason=verify_failed` → next bug |
| verify not passed | **Never** open a PR (hard rule) |

New rule: **run a baseline `verify` before touching each bug.** A broken
baseline is skipped with a clear report — this is what separates "my change broke
it" from "the repo was already broken."

### B. Fetch failures

- Each adapter is wrapped in try/except: **one source failing does not block the
  others**; warn and continue.
- `gh` not authenticated / API rate-limited / network → that source is skipped,
  with an actionable hint (e.g. "run `gh auth login`").
- Exit code: all enabled sources fail → exit≠0; partial → exit 0 + warnings. CI
  commits whatever `bugs/` state exists regardless (`... && git push || true`).
- Upstream issue 404 during refresh → local copy left as-is, no crash.

### C. PR / push failures

- push or `gh pr create` fails → **not marked fixed**; `status=skipped`,
  `skip_reason=pr_create_failed` (a non-verify failure; `attempts` not
  incremented); report the local branch name for manual `gh pr create`.
- Branch-name conflict (`autofixbug/<id>` exists) → append `-2` suffix.

### D. Clean-working-tree invariant (correctness-critical)

- **Every bug starts from a clean tree:** if a prior skip left dirty files,
  `git restore .` discards uncommitted changes before starting.
- After a successful fix+PR: switch back to base branch → clean tree → next bug.
- A failed/skipped bug never pollutes the next one.

### E. Concurrency

- `next` skips `status==in_progress`, so a second skill run picks a different
  bug (concurrency risk is already low in the semi-auto model).
- A stuck `in_progress` (run killed mid-flight) → admin manually resets
  `meta.yml` to `open` (the single human-edits-status exception).

### F. Scope / complexity

- "One focused slice": the skill does not do large multi-file rewrites. If a bug
  needs too large a change → proactively `status=skipped`,
  `skip_reason=too_complex` rather than a risky large PR.
- `next` picks a bug from a **different file/area** than open PRs (avoids branch
  conflicts); if none → stop, report "no actionable items."

### G. Config / infrastructure

- Missing `.autofixbug/config.yml` → error "run `autofixbug init` first", exit≠0.
- CI workflow template carries `permissions: contents: write` (needed to push)
  and commits as a `autofixbug-bot` identity.

### Run-end report

Each run ends with: PRs opened (with links), skipped (bucketed by
`skip_reason`), deferred, and whether `pr_cap` was hit.

## 7. Testing strategy

Principle: **deterministic engine is fully auto-tested (no network, no LLM);
the AI skill is accepted via a fixture repo, manually.** Test layout mirrors
codehealth.

### A. Engine unit tests (pure Python, external calls mocked)

| Test file | Covers | Highlight |
|-----------|--------|-----------|
| `test_model.py` | `BugRecord`, `meta.yml`/`bug.md` round-trip | — |
| `test_config.py` | config load/validate/defaults; missing-config error | — |
| `test_fetch.py` | engine "write BugRecord→`bugs/` + **preserve non-open**" | ⭐ **data-integrity contract**: new→open; open refresh preserves attempts; non-open untouched |
| `test_adapters_github.py` | GitHubIssuesAdapter field mapping | mock `gh issue list --json`; no network |
| `test_triage.py` | ranking fn | severity order, fetched_at asc, id tiebreak; frontend excluded from next but stays open |
| `test_next.py` | head selection + exit code | nothing pickable → exit≠0; skips in_progress |
| `test_verify.py` | BuildTestVerifier | both pass=pass; build fail=fail; test fail=fail; output captured |
| `test_init.py` | scaffolding | writes config/skill/CI/bugs; idempotent; language detection |
| `test_cli.py` | subcommand dispatch + exit codes | — |
| `test_io.py` | `bug.md`/`meta.yml` read/write helpers | — |

### B. Pluggable-seam contract tests

- Register a **dummy adapter** (returns canned BugRecords) → run `fetch`,
  confirm it is invoked and output lands on disk. Proves the fetch seam is
  pluggable so future 云效/Octane adapters can attach. Repeat with a dummy
  verifier.

### C. Integration test `test_integration.py`

- In a tmpdir + `git init` mini-project, run the full deterministic chain with a
  fake adapter: `init → fetch(fake) → triage → next → verify(trivial build/test)`.
- Assert `bugs/` written correctly, status preserved, head correct, verify
  result correct. No network, no LLM.

### D. Skill acceptance (manual, not CI-automated)

- `tests/fixtures/buggy-project/`: a deliberately buggy mini-project (one broken
  function + one failing test).
- Documented smoke procedure: run `/autofixbug` on the fixture, confirm it
  produces "verify passes + PR opened + meta.yml fixed." This is the acceptance
  gate for the AI loop, since LLM editing cannot be unit-tested.

### E. Smoke `test_smoke.py`

- Import package; `autofixbug --help` runs; adapter/verifier registries non-empty.

### F. Intentionally out of automated scope

- Real GitHub API calls (always mock `gh`/subprocess).
- AI editing behavior itself (covered by D's manual smoke + fixture).

## 8. Repo layout

### Tool repo (`autofixbug/`, this project)

```
autofixbug/
  pyproject.toml                      # hatchling; entry point: autofixbug = autofixbug.cli:main
  src/autofixbug/
    __init__.py
    cli.py                            # init/fetch/triage/next/verify dispatch
    config.py                         # config load/validate
    model.py                          # BugRecord, meta/bug IO
    init_project.py                   # scaffold target repo
    fetch.py                          # adapter registry + engine write+preserve
    adapters/
      __init__.py                     # FetchAdapter Protocol + registry
      base.py
      github_issues.py                # v1 adapter
    triage.py                         # ranking fn (shared by triage+next)
    next.py                           # head selection
    verify.py                         # Verifier registry + BuildTestVerifier
  templates/
    config.yml                        # default scaffold config
    skill/autofixbug/SKILL.md
    ci/autofixbug-fetch.yml
  tests/
    fixtures/                         # buggy-project, sample gh JSON, configs
    test_*.py                         # per section 7
  docs/superpowers/
    specs/2026-07-23-autofixbug-design.md   # this file
```

### Target repo after `autofixbug init`

```
<target>/
  .autofixbug/config.yml
  bugs/                               # empty until first fetch
  .claude/skills/autofixbug/SKILL.md
  .github/workflows/autofixbug-fetch.yml
```

## 9. Future enhancements (post-v1, explicitly out of scope now)

- 云效 and Octane fetch adapters (plug into the existing registry).
- Browser-sandbox verifier (Playwright) for frontend/UI bugs.
- `fetch` syncing upstream issue closure → local `fixed`.
- `autofixbug reset <id>` to unstick `in_progress` without manual edits.
- Optional full-autonomy mode (running the AI loop inside GitHub Actions via a
  Claude Code action with an API key) — deferred per the semi-auto decision.
