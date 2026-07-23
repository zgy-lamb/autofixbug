# autofixbug

Reusable auto-bug-fix engine. Pulls bug descriptions into `bugs/<id>/`, ranks them,
and feeds a `/autofixbug` AI loop that opens verified PRs. The engine itself
contains no LLM. See `docs/superpowers/specs/2026-07-23-autofixbug-design.md` for
the design and this plan for the build.
