"""Read-only Go2 DDS state probe (never publishes anything)."""

from __future__ import annotations

import math
from typing import Any

LOWSTATE_TOPICS = ("rt/lowstate", "rt/lf/lowstate")
SPORT_MODE_STATE_TOPIC = "rt/sportmodestate"


def read_state(timeout_seconds: float = 1.0) -> dict[str, object]:
    """Read one lowstate / sportmodestate sample. Channel factory must be initialised."""
    try:
        from unitree_sdk2py.core.channel import ChannelSubscriber
        from unitree_sdk2py.idl.unitree_go.msg.dds_ import LowState_, SportModeState_
    except ImportError as exc:
        return {"state_available": False, "state_error": f"unitree_sdk2py unavailable: {exc}"}
    try:
        lowstate = None
        for topic in LOWSTATE_TOPICS:
            sample = _read_one(ChannelSubscriber, topic, LowState_, timeout_seconds)
            if sample is not None:
                lowstate = summarize_lowstate(sample, topic)
                break
        sport = _read_one(ChannelSubscriber, SPORT_MODE_STATE_TOPIC, SportModeState_, timeout_seconds)
    except Exception as exc:  # pragma: no cover - hardware path
        return {"state_available": False, "state_error": f"{type(exc).__name__}: {exc}"}
    return {
        "state_available": True,
        "lowstate": lowstate or {"received": False},
        "sport_mode_state": summarize_sport_mode_state(sport) if sport is not None else {"received": False},
    }


def _read_one(subscriber_cls: Any, topic: str, msg_type: Any, timeout_seconds: float) -> Any | None:
    subscriber = subscriber_cls(topic, msg_type)
    subscriber.Init()
    try:
        return subscriber.Read(timeout_seconds)
    finally:
        subscriber.Close()


def summarize_lowstate(msg: Any, topic: str) -> dict[str, object]:
    bms = getattr(msg, "bms_state", None)
    imu = getattr(msg, "imu_state", None)
    motors = getattr(msg, "motor_state", None)
    return {
        "received": True,
        "topic": topic,
        "battery": {
            "soc": scalar(getattr(bms, "soc", None)),
            "voltage": scalar(getattr(msg, "power_v", None)),
            "current": scalar(getattr(msg, "power_a", None)),
        },
        "imu_rpy": scalar(getattr(imu, "rpy", None)),
        "motor_count": len(motors) if motors is not None else None,
    }


def summarize_sport_mode_state(msg: Any) -> dict[str, object]:
    return {
        "received": True,
        "mode": scalar(getattr(msg, "mode", None)),
        "gait_type": scalar(getattr(msg, "gait_type", None)),
        "position": scalar(getattr(msg, "position", None)),
        "velocity": scalar(getattr(msg, "velocity", None)),
        "body_height": scalar(getattr(msg, "body_height", None)),
        "error_code": scalar(getattr(msg, "error_code", None)),
    }


def scalar(value: Any) -> Any:
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    try:
        return [scalar(item) for item in list(value)]
    except TypeError:
        return repr(value)
