"""`python -m yuno.api` (or the `yuno-api` script) — launch the local server.

Reads configuration from the environment (see api/settings.py). Runs fully local
on SQLite with the demo runtime by default; set YUNO_RUNTIME=openclaw for real
agent execution.
"""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "yuno.api.app:create_app",
        factory=True,
        host=os.environ.get("YUNO_HOST", "127.0.0.1"),
        port=int(os.environ.get("YUNO_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
