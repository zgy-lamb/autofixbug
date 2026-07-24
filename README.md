# autofixbug

A reusable, deterministic bug-fetch engine. It pulls bug descriptions from sources
(v1: GitHub Issues) into a project's `bugs/<id>/` contract, ranks them, and feeds a
`/autofixbug` AI loop that opens verified, atomic PRs. The engine itself contains no
LLM; a CI workflow refreshes `bugs/` on a schedule for free.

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
