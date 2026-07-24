from __future__ import annotations
from pathlib import Path


def detect_language(root: Path) -> str:
    cpp = any(root.glob("CMakeLists.txt")) or any(root.glob("*.cpp")) or any(root.glob("*.h"))
    py = (root / "pyproject.toml").exists() or (root / "setup.py").exists() or any(root.glob("*.py"))
    if cpp and py:
        return "multi"
    if cpp:
        return "cpp"
    if py:
        return "python"
    return "any"
