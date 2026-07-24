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
   - If push or `gh pr create` fails: do NOT mark fixed. Set `meta.yml` `status: skipped`, `skip_reason: pr_create_failed` (this is a non-verify failure — do NOT increment `attempts`). Report the local branch name so it can be opened manually with `gh pr create`. Move on to the next bug.
   - Branch-name conflict (`autofixbug/<id>` already exists): append a suffix (`-2`, then `-3`, …).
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
