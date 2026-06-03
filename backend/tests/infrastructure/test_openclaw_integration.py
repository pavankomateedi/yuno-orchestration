"""Opt-in end-to-end check against the REAL `openclaw` binary.

Skipped by default — it needs OpenClaw installed and model API keys configured, so
it must never gate CI. Enable explicitly:  set OPENCLAW_E2E=1 and have `openclaw`
on PATH. This is the one place the real runtime is exercised; everything else
tests the adapter offline.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from tests.conftest import make_agent

from yuno.application.ports import AgentRequest
from yuno.infrastructure.openclaw.runtime import OpenClawRuntime

_ENABLED = os.environ.get("OPENCLAW_E2E") == "1" and shutil.which("openclaw") is not None

pytestmark = pytest.mark.skipif(
    not _ENABLED, reason="set OPENCLAW_E2E=1 with openclaw installed to run the live runtime test"
)


def test_real_openclaw_turn_returns_output(tmp_path: Path) -> None:
    runtime = OpenClawRuntime(tmp_path)
    agent = make_agent(
        id="probe",
        prompt="You are a terse echo bot. Reply with a single short sentence.",
        tools=[],
    )
    result = runtime.run_agent(
        AgentRequest(agent=agent, inbox="Say hello in five words.", run_id="e2e")
    )
    assert result.output.strip()
