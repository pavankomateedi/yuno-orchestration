"""Single promote-to-production gate.

Runs lint, type-check, the full test suite (with coverage), and the eval gate.
Exits non-zero if any stage fails, so nothing ships unless every check is green.
Run from the backend/ directory:  python scripts/verify.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
PY = sys.executable

# Make the `yuno` package importable for the eval stage (`python -m yuno.eval`),
# which doesn't read pytest's pythonpath config.
ENV = {**os.environ, "PYTHONPATH": str(BACKEND / "src"), "PYTHONIOENCODING": "utf-8"}

STAGES: list[tuple[str, list[str]]] = [
    ("ruff (lint)", [PY, "-m", "ruff", "check", "src", "tests"]),
    ("mypy (types)", [PY, "-m", "mypy"]),
    ("pytest (+coverage)", [PY, "-m", "pytest", "--cov", "--cov-report=term-missing"]),
    ("eval gate (golden set)", [PY, "-m", "yuno.eval"]),
]


def main() -> int:
    failures: list[str] = []
    for name, cmd in STAGES:
        print(f"\n=== {name} ===", flush=True)
        completed = subprocess.run(cmd, cwd=BACKEND, env=ENV)
        if completed.returncode != 0:
            failures.append(name)

    print("\n" + "=" * 60)
    if failures:
        print("VERIFY FAILED: " + ", ".join(failures))
        return 1
    print("VERIFY PASSED: lint, types, tests, and eval gate all green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
