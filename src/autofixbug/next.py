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
