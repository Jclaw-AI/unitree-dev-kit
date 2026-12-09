"""Shared types: action specs, driver interface and results."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

QUERY = "query"      # read-only, always allowed
SETTING = "setting"  # changes robot settings (volume, obstacle avoidance...)
MOTION = "motion"    # makes the robot move


@dataclass(frozen=True)
class ActionSpec:
    id: str
    kind: str
    ja: str
    en: str
    confirm: bool = False
    risk: str = "low"
    params: tuple[str, ...] = ()
    timeout_seconds: float = 10.0

    @property
    def writes(self) -> bool:
        return self.kind in (SETTING, MOTION)


@dataclass(frozen=True)
class DriverReply:
    ok: bool
    message: str
    data: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Result:
    status: str  # done | failed | blocked | needs_confirmation | stopped
    action: str
    message: str
    physical: bool = False
    data: dict[str, object] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in ("done", "stopped")

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "action": self.action,
            "message": self.message,
            "physical": self.physical,
            "data": self.data,
        }


AbortCheck = Callable[[], bool]


class Driver(Protocol):
    """Backend that talks to a robot (real, simulated or mocked).

    Drivers do *not* enforce policy; :class:`~unitree_dev_kit.safety.SafeController`
    does. Drivers must still keep every motion bounded in time and must make
    ``stop()`` safe to call at any moment, from any thread.
    """

    model: str
    backend: str
    physical: bool

    def connect(self) -> None: ...

    def close(self) -> None: ...

    def stop(self) -> DriverReply: ...

    def state(self) -> dict[str, object]: ...

    def perform(self, action: ActionSpec, params: dict[str, float], should_abort: AbortCheck) -> DriverReply: ...

    def snapshot(self) -> bytes: ...


def sleep_unless_aborted(seconds: float, should_abort: AbortCheck, tick: float = 0.05,
                         sleep: Callable[[float], None] | None = None) -> bool:
    """Sleep up to ``seconds``; return ``False`` early if ``should_abort()`` turns true."""
    import time

    sleeper = sleep or time.sleep
    remaining = max(0.0, seconds)
    while remaining > 0:
        if should_abort():
            return False
        step = min(tick, remaining)
        sleeper(step)
        remaining -= step
    return not should_abort()
