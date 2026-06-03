"""API surface tests via FastAPI's TestClient against an in-memory, seeded app
with the deterministic demo runtime. All routes live under /api so one CloudFront
distribution can serve the SPA and proxy the API on a single domain."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from yuno.api.app import create_app
from yuno.api.container import build_container
from yuno.api.settings import Settings


@pytest.fixture
def client() -> Iterator[TestClient]:
    container = build_container(Settings(db_path=":memory:", runtime="demo", seed=True))
    with TestClient(create_app(container)) as test_client:
        yield test_client


def test_health_reports_runtime(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok", "runtime": "demo"}


def test_seeded_collections_are_served(client: TestClient) -> None:
    assert len(client.get("/api/agents").json()) == 6
    assert len(client.get("/api/templates").json()) == 6
    assert {w["id"] for w in client.get("/api/workflows").json()} == {"dev", "research", "support"}


def test_agent_crud_round_trip(client: TestClient) -> None:
    new = client.get("/api/agents/atlas").json()
    new["id"] = "scout"
    new["name"] = "Scout"
    assert client.post("/api/agents", json=new).status_code == 201
    assert client.get("/api/agents/scout").json()["name"] == "Scout"

    new["role"] = "Recon"
    assert client.put("/api/agents/scout", json=new).json()["role"] == "Recon"

    assert client.delete("/api/agents/scout").status_code == 204
    assert client.get("/api/agents/scout").status_code == 404


def _await_run(client: TestClient, run_id: str, timeout: float = 5.0) -> dict:
    """Poll /runs/{id} until the async run leaves the RUNNING state."""
    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        summary = client.get(f"/api/runs/{run_id}").json()
        if summary and summary.get("status") != "running":
            return summary
        time.sleep(0.02)
    raise AssertionError(f"run {run_id} did not finish within {timeout}s")


def test_running_dev_workflow_completes_and_persists(client: TestClient) -> None:
    accepted = client.post("/api/workflows/dev/run", json={"trigger": "Push to main"})
    assert accepted.status_code == 202  # returns immediately, runs in background
    run_id = accepted.json()["run_id"]

    summary = _await_run(client, run_id)
    assert summary["status"] == "completed"
    assert summary["terminal"] == "Shipped to staging"

    # The full inter-agent trail is queryable for the monitoring UI.
    messages = client.get(f"/api/runs/{run_id}/messages").json()
    assert len(messages) > 0
    assert len(client.get("/api/runs").json()) == 1


def test_run_is_accepted_immediately_and_pollable(client: TestClient) -> None:
    # The POST must return 202 + a run_id without blocking on execution (the 504
    # fix), and the run must be immediately visible as RUNNING before it finishes.
    accepted = client.post("/api/workflows/dev/run", json={"trigger": "go"})
    assert accepted.status_code == 202
    run_id = accepted.json()["run_id"]
    assert accepted.json()["status"] == "running"
    # It's recorded right away (status running or already finished if very fast).
    assert client.get(f"/api/runs/{run_id}").json()["run_id"] == run_id
    _await_run(client, run_id)  # let the daemon thread finish before teardown


def test_unknown_agent_returns_404(client: TestClient) -> None:
    assert client.get("/api/agents/ghost").status_code == 404


def test_feed_websocket_replays_recent_events(client: TestClient) -> None:
    # A run emits feed events into the broadcaster's recent buffer; a freshly
    # connected socket replays them, so we can assert without race-prone timing.
    accepted = client.post("/api/workflows/dev/run", json={"trigger": "go"})
    _await_run(client, accepted.json()["run_id"])
    with client.websocket_connect("/api/ws/feed") as ws:
        event = ws.receive_json()
    assert "kind" in event and "t" in event
