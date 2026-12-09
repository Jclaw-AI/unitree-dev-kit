"""Safety layer: speed limits, confirmation, operator checklist and e-stop.

Every command from the CLI, the rule parser or an LLM goes through
:class:`SafeController`. An LLM can *propose* an action, but it can never
confirm one, raise a limit or bypass the e-stop.

This is a software layer. It does **not** replace a hardware emergency stop.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass

from .actions import MOTION, ActionSpec, Driver, Result
from .config import SafetyConfig


@dataclass(frozen=True)
class Clamped:
    params: dict[str, float]
    adjusted: tuple[str, ...]


def clamp_motion_params(params: dict[str, object], safety: SafetyConfig, default_seconds: float = 1.0) -> Clamped:
    """Clamp velocity / duration params to the configured limits.

    Unknown or non-finite values become 0. Duration is always bounded.
    """
    limits = {
        "vx": safety.max_linear_speed,
        "vy": safety.max_lateral_speed,
        "vyaw": safety.max_yaw_speed,
    }
    out: dict[str, float] = {}
    adjusted: list[str] = []
    for key, limit in limits.items():
        value = _finite(params.get(key, 0.0))
        clipped = max(-limit, min(limit, value))
        if clipped != value:
            adjusted.append(key)
        out[key] = clipped
    seconds = _finite(params.get("seconds", default_seconds)) or default_seconds
    bounded = max(0.1, min(safety.max_move_seconds, seconds))
    if bounded != seconds:
        adjusted.append("seconds")
    out["seconds"] = bounded
    return Clamped(out, tuple(adjusted))


def missing_checklist_items(safety: SafetyConfig) -> tuple[str, ...]:
    c = safety.checklist
    missing = []
    if c.onsite_people < safety.min_onsite_people:
        missing.append("onsite_people")
    if not c.hard_estop_verified:
        missing.append("hard_estop_verified")
    if not c.independent_estop_operator:
        missing.append("independent_estop_operator")
    if not c.test_area_isolated:
        missing.append("test_area_isolated")
    if not c.support_or_harness_ready:
        missing.append("support_or_harness_ready")
    if not c.battery_checked:
        missing.append("battery_checked")
    return tuple(missing)


class EStop:
    """Latched software e-stop. Once engaged, motion stays blocked until reset."""

    def __init__(self) -> None:
        self._engaged = threading.Event()
        self.reason = ""

    @property
    def engaged(self) -> bool:
        return self._engaged.is_set()

    def trigger(self, reason: str = "manual") -> None:
        self.reason = reason
        self._engaged.set()

    def reset(self) -> None:
        self.reason = ""
        self._engaged.clear()


class SafeController:
    def __init__(self, driver: Driver, catalog: dict[str, ActionSpec], safety: SafetyConfig,
                 *, checklist_required: bool = False) -> None:
        self.driver = driver
        self.catalog = catalog
        self.safety = safety
        self.checklist_required = checklist_required or safety.require_checklist
        self.estop = EStop()
        self._interrupt = threading.Event()
        self._lock = threading.Lock()

    # --- stop paths -------------------------------------------------------
    def stop(self, reason: str = "stop") -> Result:
        """Stop current motion now. Never blocked by any policy."""
        self._interrupt.set()
        reply = self.driver.stop()
        return Result("stopped" if reply.ok else "failed", "stop", reply.message,
                      physical=self.driver.physical, data={"reason": reason, **reply.data})

    def emergency_stop(self, reason: str = "emergency") -> Result:
        """Stop and latch: further motion is refused until :meth:`reset_estop`."""
        self.estop.trigger(reason)
        result = self.stop(reason)
        return Result(result.status, "emergency_stop", result.message, result.physical,
                      {**result.data, "estop_latched": True})

    def reset_estop(self) -> None:
        self.estop.reset()

    # --- policy -----------------------------------------------------------
    def check(self, action_id: str, *, confirmed: bool = False) -> Result | None:
        """Return a blocking :class:`Result`, or ``None`` if the action may run."""
        spec = self.catalog.get(action_id)
        if spec is None:
            return Result("failed", action_id, f"未対応のアクションです: {action_id}")
        if spec.kind == MOTION and self.estop.engaged:
            return Result("blocked", action_id, "緊急停止中です。解除するまで動作できません。",
                          data={"reason": "estop_engaged", "estop_reason": self.estop.reason})
        if spec.writes and self.driver.physical:
            if self.safety.read_only:
                return Result("blocked", action_id,
                              "read_only モードです。設定ファイルで safety.read_only = false にしてください。",
                              data={"reason": "read_only"})
            if spec.kind == MOTION and self.checklist_required:
                missing = missing_checklist_items(self.safety)
                if missing:
                    return Result("blocked", action_id, "安全チェックリストが未完了です。",
                                  data={"reason": "checklist", "missing": list(missing)})
        needs_confirm = spec.kind == MOTION or spec.confirm
        if needs_confirm and self.safety.require_confirmation and not confirmed:
            return Result("needs_confirmation", action_id, f"「{spec.ja}」を実行します。よろしいですか？",
                          data={"risk": spec.risk})
        return None

    def request(self, action_id: str, params: dict[str, object] | None = None, *, confirmed: bool = False) -> Result:
        if action_id == "stop":
            return self.stop("requested")
        blocked = self.check(action_id, confirmed=confirmed)
        if blocked is not None:
            return blocked
        spec = self.catalog[action_id]
        clean: dict[str, float] = {}
        adjusted: tuple[str, ...] = ()
        if "seconds" in spec.params or "vx" in spec.params:
            clamped = clamp_motion_params(params or {}, self.safety)
            clean, adjusted = clamped.params, clamped.adjusted
        with self._lock:
            self._interrupt.clear()
            try:
                reply = self.driver.perform(spec, clean, self._should_abort)
            except Exception as exc:  # make sure the robot is stopped on any driver error
                if spec.kind == MOTION:
                    self.driver.stop()
                return Result("failed", action_id, f"{type(exc).__name__}: {exc}", self.driver.physical)
        data = dict(reply.data)
        if clean:
            data["params"] = clean
        if adjusted:
            data["clamped"] = list(adjusted)
        status = "done" if reply.ok else "failed"
        if self._interrupt.is_set() and spec.kind == MOTION:
            status = "stopped"
        return Result(status, action_id, reply.message, self.driver.physical and spec.writes, data)

    def _should_abort(self) -> bool:
        return self._interrupt.is_set() or self.estop.engaged


def _finite(value: object) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0
