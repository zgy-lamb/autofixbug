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


register(GitHubIssuesAdapter())
