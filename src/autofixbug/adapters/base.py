from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol, Optional, Callable, TYPE_CHECKING
if TYPE_CHECKING:
    from ..config import Config
    from ..model import BugRecord


@dataclass
class AdapterCtx:
    config: "Config"
    run_gh: Callable[[list[str]], str]


class FetchAdapter(Protocol):
    name: str
    prefix: str
    def fetch(self, ctx: AdapterCtx) -> list["BugRecord"]: ...


_REGISTRY: dict[str, "FetchAdapter"] = {}


def register(adapter: "FetchAdapter") -> "FetchAdapter":
    _REGISTRY[adapter.name] = adapter
    return adapter


def resolve_adapter(name: str) -> Optional["FetchAdapter"]:
    return _REGISTRY.get(name)
