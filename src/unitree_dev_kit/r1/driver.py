"""R1 drivers: in-memory mock and the official ``unitree_sdk2py`` R1 LocoClient."""

from __future__ import annotations

from typing import Any

from ..actions import AbortCheck, ActionSpec, DriverReply, sleep_unless_aborted
from ..mock_image import MOCK_JPEG

FSM_DAMP = 1
FSM_LIE_TO_STAND = 701
FSM_STAND_TO_LIE = 702
FSM_START = 811
TASK_WAVE = 0
TASK_WAVE_TURN = 1
TASK_SHAKE_START = 2
TASK_SHAKE_END = 3


class MockR1Driver:
    """Simulates R1 FSM state and odometry. No hardware needed."""

    model = "r1"
    backend = "mock"
    physical = False

    def __init__(self) -> None:
        self.fsm = "lying"
        self.locomotion = False
        self.x = self.yaw = 0.0
        self.log: list[str] = []

    def connect(self) -> None:
        self.log.append("connect")

    def close(self) -> None:
        self.log.append("close")

    def stop(self) -> DriverReply:
        self.log.append("SetVelocity(0)")
        return DriverReply(True, "停止しました", {"sdk_method": "SetVelocity(0,0,0)"})

    def state(self) -> dict[str, object]:
        return {"connected": True, "backend": self.backend, "fsm": self.fsm,
                "locomotion": self.locomotion, "x": round(self.x, 3), "yaw": round(self.yaw, 3)}

    def snapshot(self) -> bytes:
        return MOCK_JPEG

    def perform(self, action: ActionSpec, params: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        self.log.append(action.id)
        if action.id == "damp":
            self.fsm, self.locomotion = "damp", False
            return DriverReply(True, "脱力モードにしました", {"fsm_id": FSM_DAMP})
        if action.id == "stand_up":
            self.fsm = "standing"
            return DriverReply(True, "起き上がりました", {"fsm_id": FSM_LIE_TO_STAND})
        if action.id == "lie_down":
            self.fsm, self.locomotion = "lying", False
            return DriverReply(True, "横になりました", {"fsm_id": FSM_STAND_TO_LIE})
        if action.id == "start_locomotion":
            if self.fsm != "standing":
                return DriverReply(False, "立っていないので歩行モードにできません。")
            self.locomotion = True
            return DriverReply(True, "歩行モードにしました", {"fsm_id": FSM_START})
        if action.id in ("wave_hand", "wave_hand_turn", "shake_hand"):
            if self.fsm != "standing":
                return DriverReply(False, "立っていないので実行できません。")
            return DriverReply(True, {"wave_hand": "手を振りました", "wave_hand_turn": "振り向いて手を振りました",
                                      "shake_hand": "握手しました"}[action.id])
        if action.id == "move":
            if not self.locomotion:
                return DriverReply(False, "歩行モードではありません。先に「歩行モード」を開始してください。")
            if should_abort():
                return DriverReply(True, "移動を途中で停止しました")
            self.x += params["vx"] * params["seconds"]
            self.yaw += params["vyaw"] * params["seconds"]
            self.stop()
            return DriverReply(True, "移動しました", {"sdk_method": "SetVelocity"})
        if action.id == "query_state":
            return DriverReply(True, f"今の状態は {self.fsm} です。", self.state())
        return DriverReply(False, f"mock: 未実装のアクション {action.id}")


class SdkR1Driver:
    """Official SDK backend for R1 (``unitree_sdk2py.r1.loco.r1_loco_client.LocoClient``)."""

    model = "r1"
    physical = True

    def __init__(self, network_interface: str, domain_id: int = 0, timeout_seconds: float = 3.0,
                 backend: str = "sdk") -> None:
        self.backend = backend
        self.physical = backend == "sdk"
        self.network_interface = network_interface
        self.domain_id = domain_id
        self.timeout_seconds = timeout_seconds
        self._loco: Any = None

    def connect(self) -> None:
        try:
            from unitree_sdk2py.core.channel import ChannelFactoryInitialize
            from unitree_sdk2py.r1.loco.r1_loco_client import LocoClient
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError(
                "unitree_sdk2py（R1 対応版）が見つかりません。docs/sdk-setup.md を参照してください。"
                f" ({exc})"
            ) from exc
        ChannelFactoryInitialize(self.domain_id, self.network_interface)
        self._loco = LocoClient()
        self._loco.SetTimeout(self.timeout_seconds)
        self._loco.Init()

    def close(self) -> None:
        self._loco = None

    def stop(self) -> DriverReply:
        if self._loco is None:
            return DriverReply(False, "未接続です")
        code = self._loco.SetVelocity(0.0, 0.0, 0.0, 1.0)
        return _reply(code, "停止しました", "SetVelocity(0,0,0)")

    def state(self) -> dict[str, object]:
        out: dict[str, object] = {"backend": self.backend, "interface": self.network_interface,
                                  "domain_id": self.domain_id}
        try:
            from unitree_sdk2py.core.channel import ChannelSubscriber
            from unitree_sdk2py.idl.unitree_hg.msg.dds_ import LowState_
        except ImportError as exc:
            out["state_error"] = f"unitree_sdk2py unavailable: {exc}"
            return out
        try:
            sub = ChannelSubscriber("rt/lowstate", LowState_)
            sub.Init()
            try:
                msg = sub.Read(self.timeout_seconds)
            finally:
                sub.Close()
        except Exception as exc:  # pragma: no cover - hardware path
            out["state_error"] = f"{type(exc).__name__}: {exc}"
            return out
        if msg is None:
            out["lowstate"] = {"received": False}
            return out
        imu = getattr(msg, "imu_state", None)
        out["lowstate"] = {
            "received": True,
            "mode_machine": getattr(msg, "mode_machine", None),
            "imu_rpy": list(getattr(imu, "rpy", []) or []),
            "motor_count": len(getattr(msg, "motor_state", []) or []),
        }
        return out

    def snapshot(self) -> bytes:
        raise RuntimeError("R1 のカメラ取得はこのキットではまだ未対応です（docs/r1.md 参照）")

    def perform(self, action: ActionSpec, params: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        if self._loco is None:
            return DriverReply(False, "未接続です。connect() を先に呼んでください。")
        fsm = {"damp": FSM_DAMP, "stand_up": FSM_LIE_TO_STAND, "lie_down": FSM_STAND_TO_LIE,
               "start_locomotion": FSM_START}
        if action.id in fsm:
            return _reply(self._loco.SetFsmId(fsm[action.id]), f"{action.ja}を指示しました",
                          f"SetFsmId({fsm[action.id]})")
        if action.id == "wave_hand":
            return _reply(self._loco.SetTaskId(TASK_WAVE), "手を振りました", "SetTaskId(0)")
        if action.id == "wave_hand_turn":
            return _reply(self._loco.SetTaskId(TASK_WAVE_TURN), "振り向いて手を振りました", "SetTaskId(1)")
        if action.id == "shake_hand":
            code = self._loco.SetTaskId(TASK_SHAKE_START)
            if code != 0:
                return _reply(code, "", "SetTaskId(2)")
            try:
                sleep_unless_aborted(params.get("seconds", 3.0), should_abort)
            finally:
                end = self._loco.SetTaskId(TASK_SHAKE_END)
            return _reply(end, "握手しました", "SetTaskId(2->3)")
        if action.id == "move":
            return self._bounded_move(params, should_abort)
        if action.id == "query_state":
            return DriverReply(True, "状態を取得しました。", self.state())
        return DriverReply(False, f"未対応のアクションです: {action.id}")

    def _bounded_move(self, p: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        # SetVelocity carries its own duration, so the robot stops on its side too;
        # we still send an explicit zero-velocity command at the end / on abort.
        aborted = False
        try:
            code = self._loco.SetVelocity(p["vx"], p["vy"], p["vyaw"], p["seconds"])
            if code != 0:
                return _reply(code, "", "SetVelocity")
            aborted = not sleep_unless_aborted(p["seconds"], should_abort)
        finally:
            stop_code = self._loco.SetVelocity(0.0, 0.0, 0.0, 1.0)
        if stop_code != 0:
            return DriverReply(False, "移動後の停止に失敗しました。ハードウェア非常停止で止めてください。",
                               {"stop_code": stop_code})
        return DriverReply(True, "移動を途中で停止しました" if aborted else "移動しました",
                           {"sdk_method": "SetVelocity"})


def _reply(code: Any, message: str, method: str) -> DriverReply:
    # Some LocoClient helpers return None instead of a status code.
    if code in (0, None):
        return DriverReply(True, message, {"sdk_method": method, "code": code})
    return DriverReply(False, f"{method} が失敗しました (code={code})", {"sdk_method": method, "code": code})

