"""Real Clock adapter. Tests use FrozenClock; production uses wall-clock time."""

from __future__ import annotations

from datetime import datetime


class SystemClock:
    def timestamp(self) -> str:
        return datetime.now().strftime("%H:%M:%S")
