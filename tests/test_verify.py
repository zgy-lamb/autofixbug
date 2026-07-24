from pathlib import Path
from autofixbug.config import Config
from autofixbug.verify import run_verify, resolve_verifier, VerifyResult, BuildTestVerifier

def test_run_verify_pass(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "true", "test_cmd": "true"}}, root=tmp_path)
    assert run_verify(cfg) is True

def test_run_verify_fail_on_build(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "false", "test_cmd": "true"}}, root=tmp_path)
    assert run_verify(cfg) is False

def test_run_verify_fail_on_test(tmp_path):
    cfg = Config(raw={"project": {"build_cmd": "true", "test_cmd": "false"}}, root=tmp_path)
    assert run_verify(cfg) is False

def test_run_verify_skips_unset(tmp_path):
    cfg = Config(raw={"project": {}}, root=tmp_path)
    assert run_verify(cfg) is True

def test_buildtest_verifier_registered_with_output():
    v = resolve_verifier("build_test")
    assert isinstance(v, BuildTestVerifier)
    res = VerifyResult(passed=True, output="ok")
    assert res.passed is True
