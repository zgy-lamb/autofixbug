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
