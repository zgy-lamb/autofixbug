from __future__ import annotations
from .config import Config
from .model import BugRecord, Status


def auto_fixable(bug: BugRecord, config: Config) -> bool:
    return bug.area != "frontend"


def _rank_key(bug: BugRecord, config: Config):
    """Shared ranking key so triage report and `rank` selection never diverge."""
    order = {s: i for i, s in enumerate(config.severity_order)}
    order_index = order.get(bug.severity, len(config.severity_order))
    return (order_index, bug.fetched_at, bug.id)


def rank(bugs: list[BugRecord], config: Config) -> list[BugRecord]:
    open_only = [b for b in bugs if b.status is Status.OPEN]
    return sorted(open_only, key=lambda b: _rank_key(b, config))


def triage_report(bugs: list[BugRecord], config: Config) -> str:
    rows = ["id\tseverity\tarea\tstatus\tfixable"]
    for b in sorted(bugs, key=lambda b: _rank_key(b, config)):
        fixable = "yes" if (b.status is Status.OPEN and auto_fixable(b, config)) else "no"
        rows.append(f"{b.id}\t{b.severity}\t{b.area}\t{b.status.value}\t{fixable}")
    return "\n".join(rows) + "\n"
