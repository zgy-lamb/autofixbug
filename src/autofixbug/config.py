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
        return self.raw.get("project", {}) or {}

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
        return (self.raw.get("fetch") or {}).get("sources", []) or []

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
