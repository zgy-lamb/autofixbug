from __future__ import annotations
import subprocess
from dataclasses import dataclass
from typing import Protocol, Optional, TYPE_CHECKING
if TYPE_CHECKING:
    from .config import Config


@dataclass
class VerifyResult:
    passed: bool
    output: str


class Verifier(Protocol):
    name: str
    def verify(self, ctx) -> VerifyResult: ...


_REGISTRY: dict[str, Verifier] = {}


def register_verifier(v: Verifier) -> Verifier:
    _REGISTRY[v.name] = v
    return v


def resolve_verifier(name: str) -> Optional[Verifier]:
    return _REGISTRY.get(name)


class _Ctx:
    def __init__(self, config):
        self.config = config


class BuildTestVerifier:
    name = "build_test"

    def verify(self, ctx) -> VerifyResult:
        config = ctx.config
        out: list[str] = []
        for cmd in (config.build_cmd, config.test_cmd):
            if not cmd:
                continue
            proc = subprocess.run(cmd, cwd=config.root, shell=True,
                                  capture_output=True, text=True)
            out.append(f"$ {cmd}\n{proc.stdout}{proc.stderr}")
            if proc.returncode != 0:
                return VerifyResult(passed=False, output="\n".join(out))
        return VerifyResult(passed=True, output="\n".join(out))


# Register an INSTANCE so the registry holds a callable object whose `.verify(ctx)`
# resolves correctly (mirrors the adapters' `register(Adapter())` pattern).
register_verifier(BuildTestVerifier())


# SECURITY: build_cmd/test_cmd are run through a shell because build/test commands
# legitimately need shell features (&&, env vars, pipes). This is safe ONLY because
# the command source is the project's own committed .autofixbug/config.yml — a
# trusted, reviewed artifact (same trust level as a Makefile target). It must NEVER
# be fed untrusted/external input.
def run_verify(config) -> bool:
    v = resolve_verifier("build_test") or BuildTestVerifier()
    return v.verify(_Ctx(config)).passed
