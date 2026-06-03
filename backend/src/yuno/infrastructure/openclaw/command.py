"""The subprocess seam. Isolating the actual process spawn behind a Protocol lets
the adapter be unit-tested offline with a fake runner — the real `openclaw` binary
is only exercised by an opt-in integration test."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@runtime_checkable
class CommandRunner(Protocol):
    def run(self, args: list[str], cwd: Path, timeout: float) -> CommandResult: ...


class SubprocessCommandRunner:
    """Runs the real command. UTF-8 decoded, output captured, never shell=True."""

    def run(self, args: list[str], cwd: Path, timeout: float) -> CommandResult:
        completed = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            check=False,
        )
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)
