from __future__ import annotations
import argparse
import sys
from pathlib import Path

from .config import load_config
from .fetch import fetch_bugs
from .init_project import scaffold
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
    return 1 if summary["all_failed"] else 0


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


def _cmd_init(args) -> int:
    scaffold(Path(args.project))
    print("init: scaffolded .autofixbug/ + skill + CI + bugs/")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="autofixbug")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("fetch", _cmd_fetch), ("triage", _cmd_triage),
                     ("next", _cmd_next), ("verify", _cmd_verify),
                     ("init", _cmd_init)):
        sp = sub.add_parser(name)
        sp.add_argument("--project", default=".")
        sp.set_defaults(fn=fn)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
