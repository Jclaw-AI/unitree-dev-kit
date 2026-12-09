"""Go2 drivers: an in-memory mock and the official ``unitree_sdk2py`` backend.

The SDK backend only *imports* ``unitree_sdk2py`` (BSD-3-Clause, installed
separately by the user). No Unitree source code is bundled in this project.
"""

from __future__ import annotations

import math
import time
from typing import Any

from ..actions import MOTION, AbortCheck, ActionSpec, DriverReply, sleep_unless_aborted
from ..mock_image import MOCK_JPEG
from .state import read_state

MOVE_TICK_SECONDS = 0.1


class MockGo2Driver:
    """Simulates Go2 posture, odometry, battery and settings. No hardware needed."""

    model = "go2"
    backend = "mock"
    physical = False

    def __init__(self, *, sleep=None, time_scale: float = 0.0) -> None:
        # time_scale=0 -> motions complete instantly (tests / CI); 1.0 -> real time
        self._sleep = sleep or time.sleep
        self.time_scale = time_scale
        self.posture = "lying"
        self.x = self.y = self.yaw = 0.0
        self.battery = 87.0
        self.volume = 5
        self.brightness = 5
        self.obstacle_avoid = True
        self.moving = False
        self.log: list[str] = []

    def connect(self) -> None:
        self.log.append("connect")

    def close(self) -> None:
        self.log.append("close")

    def stop(self) -> DriverReply:
        self.moving = False
        self.log.append("StopMove")
        return DriverReply(True, "停止しました", {"sdk_method": "StopMove"})

    def state(self) -> dict[str, object]:
        return {
            "connected": True,
            "backend": self.backend,
            "posture": self.posture,
            "position": [round(self.x, 3), round(self.y, 3)],
            "yaw": round(self.yaw, 3),
            "battery": {"soc": round(self.battery, 1)},
            "volume": self.volume,
            "brightness": self.brightness,
            "obstacle_avoid": self.obstacle_avoid,
        }

    def snapshot(self) -> bytes:
        return MOCK_JPEG

    def perform(self, action: ActionSpec, params: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        self.log.append(action.id)
        if action.kind == MOTION:
            self.battery = max(0.0, self.battery - 0.2)
        handler = getattr(self, f"_do_{action.id}", None)
        if handler is None:
            return DriverReply(False, f"mock: 未実装のアクション {action.id}")
        return handler(params, should_abort)

    # --- motions -----------------------------------------------------------
    def _do_stand_up(self, _p, _a):
        self.posture = "standing"
        return DriverReply(True, "立ち上がりました", {"sdk_method": "StandUp"})

    def _do_lie_down(self, _p, _a):
        self.posture = "lying"
        return DriverReply(True, "伏せました", {"sdk_method": "StandDown"})

    def _do_balance_stand(self, _p, _a):
        return self._standing_only("バランス立ちにしました", "BalanceStand")

    def _do_recovery_stand(self, _p, _a):
        self.posture = "standing"
        return DriverReply(True, "起き上がりました", {"sdk_method": "RecoveryStand"})

    def _do_hello(self, _p, _a):
        return self._standing_only("前足で挨拶しました", "Hello")

    def _do_stretch(self, _p, _a):
        return self._standing_only("伸びをしました", "Stretch")

    def _do_dance1(self, _p, _a):
        return self._standing_only("ダンスしました", "Dance1")

    def _do_dance2(self, _p, _a):
        return self._standing_only("体をひねりました", "Dance2")

    def _do_move(self, p, should_abort):
        if self.posture != "standing":
            return DriverReply(False, "立っていないので移動できません。先に「立って」と指示してください。")
        self.moving = True
        elapsed = 0.0
        completed = True
        while elapsed < p["seconds"] - 1e-9:
            if should_abort() or not self.moving:
                completed = False
                break
            dt = min(MOVE_TICK_SECONDS, p["seconds"] - elapsed)
            self.yaw += p["vyaw"] * dt
            self.x += (p["vx"] * math.cos(self.yaw) - p["vy"] * math.sin(self.yaw)) * dt
            self.y += (p["vx"] * math.sin(self.yaw) + p["vy"] * math.cos(self.yaw)) * dt
            if self.time_scale:
                self._sleep(dt * self.time_scale)
            elapsed += dt
        self.stop()
        msg = "移動しました" if completed else "移動を途中で停止しました"
        return DriverReply(True, msg, {"sdk_method": "Move+StopMove", "elapsed_seconds": round(elapsed, 2)})

    def _standing_only(self, message: str, method: str) -> DriverReply:
        if self.posture != "standing":
            return DriverReply(False, "立っていないので実行できません。先に「立って」と指示してください。")
        return DriverReply(True, message, {"sdk_method": method})

    # --- settings / queries --------------------------------------------------
    def _do_obstacle_avoid_on(self, _p, _a):
        self.obstacle_avoid = True
        return DriverReply(True, "障害物回避をオンにしました")

    def _do_obstacle_avoid_off(self, _p, _a):
        self.obstacle_avoid = False
        return DriverReply(True, "障害物回避をオフにしました")

    def _do_volume_up(self, _p, _a):
        self.volume = min(10, self.volume + 1)
        return DriverReply(True, f"音量を {self.volume} に上げました", {"volume": self.volume})

    def _do_volume_down(self, _p, _a):
        self.volume = max(0, self.volume - 1)
        return DriverReply(True, f"音量を {self.volume} に下げました", {"volume": self.volume})

    def _do_query_state(self, _p, _a):
        label = "立っています" if self.posture == "standing" else "伏せています"
        return DriverReply(True, f"つながっています。今は{label}。", self.state())

    def _do_query_battery(self, _p, _a):
        return DriverReply(True, f"今のバッテリー残量は{round(self.battery)}%です。", {"soc": round(self.battery, 1)})

    def _do_query_volume(self, _p, _a):
        return DriverReply(True, f"今の音量は{self.volume}です。", {"volume": self.volume})

    def _do_query_brightness(self, _p, _a):
        return DriverReply(True, f"今の明るさは{self.brightness}です。", {"brightness": self.brightness})

    def _do_query_obstacle_avoid(self, _p, _a):
        label = "オン" if self.obstacle_avoid else "オフ"
        return DriverReply(True, f"障害物回避は{label}です。", {"obstacle_avoid": self.obstacle_avoid})


class SdkGo2Driver:
    """Official SDK backend (real robot, or ``sim`` = unitree_mujoco on loopback)."""

    model = "go2"
    physical = True

    def __init__(self, network_interface: str, domain_id: int = 0, timeout_seconds: float = 3.0,
                 backend: str = "sdk") -> None:
        self.backend = backend
        self.physical = backend == "sdk"
        self.network_interface = network_interface
        self.domain_id = domain_id
        self.timeout_seconds = timeout_seconds
        self._sport: Any = None
        self._vui: Any = None
        self._obstacles: Any = None
        self._robot_state: Any = None
        self._video: Any = None

    def connect(self) -> None:
        try:
            from unitree_sdk2py.core.channel import ChannelFactoryInitialize
            from unitree_sdk2py.go2.obstacles_avoid.obstacles_avoid_client import ObstaclesAvoidClient
            from unitree_sdk2py.go2.robot_state.robot_state_client import RobotStateClient
            from unitree_sdk2py.go2.sport.sport_client import SportClient
            from unitree_sdk2py.go2.video.video_client import VideoClient
            from unitree_sdk2py.go2.vui.vui_client import VuiClient
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RuntimeError(
                "unitree_sdk2py が見つかりません。docs/sdk-setup.md を参照してインストールしてください。"
                f" ({exc})"
            ) from exc
        ChannelFactoryInitialize(self.domain_id, self.network_interface)
        clients = []
        for cls in (SportClient, VuiClient, ObstaclesAvoidClient, RobotStateClient, VideoClient):
            client = cls()
            client.SetTimeout(self.timeout_seconds)
            client.Init()
            clients.append(client)
        self._sport, self._vui, self._obstacles, self._robot_state, self._video = clients

    def close(self) -> None:
        self._sport = self._vui = self._obstacles = self._robot_state = self._video = None

    def stop(self) -> DriverReply:
        if self._sport is None:
            return DriverReply(False, "未接続です")
        code = self._sport.StopMove()
        return DriverReply(code == 0, "停止しました" if code == 0 else f"停止に失敗しました (code={code})",
                           {"sdk_method": "StopMove", "code": code})

    def state(self) -> dict[str, object]:
        out: dict[str, object] = {"backend": self.backend, "interface": self.network_interface,
                                  "domain_id": self.domain_id}
        if self._robot_state is not None:
            try:
                code, services = self._robot_state.ServiceList()
                out["service_list_code"] = code
                out["services"] = [
                    {"name": getattr(s, "name", None), "status": getattr(s, "status", None)}
                    for s in list(services or [])
                ]
            except Exception as exc:  # pragma: no cover - hardware path
                out["service_list_error"] = f"{type(exc).__name__}: {exc}"
        out.update(read_state(self.timeout_seconds))
        return out

    def snapshot(self) -> bytes:
        if self._video is None:
            raise RuntimeError("未接続です")
        code, data = self._video.GetImageSample()
        if code != 0 or not data:
            raise RuntimeError(f"画像を取得できませんでした (code={code})")
        return bytes(data)

    def perform(self, action: ActionSpec, params: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        if self._sport is None:
            return DriverReply(False, "未接続です。connect() を先に呼んでください。")
        simple = {
            "stand_up": ("StandUp", "立ち上がりました"),
            "lie_down": ("StandDown", "伏せました"),
            "balance_stand": ("BalanceStand", "バランス立ちにしました"),
            "recovery_stand": ("RecoveryStand", "起き上がりました"),
            "hello": ("Hello", "前足で挨拶しました"),
            "stretch": ("Stretch", "伸びをしました"),
            "dance1": ("Dance1", "ダンスしました"),
            "dance2": ("Dance2", "体をひねりました"),
        }
        if action.id in simple:
            method, message = simple[action.id]
            code = getattr(self._sport, method)()
            return _reply(code, message, method)
        if action.id == "move":
            return self._bounded_move(params, should_abort)
        if action.id in ("obstacle_avoid_on", "obstacle_avoid_off"):
            on = action.id.endswith("_on")
            code = self._obstacles.SwitchSet(on)
            return _reply(code, f"障害物回避を{'オン' if on else 'オフ'}にしました", "ObstaclesAvoidClient.SwitchSet")
        if action.id in ("volume_up", "volume_down"):
            code, current = self._vui.GetVolume()
            if code != 0:
                return _reply(code, "", "VuiClient.GetVolume")
            new = min(10, current + 1) if action.id == "volume_up" else max(0, current - 1)
            return _reply(self._vui.SetVolume(new), f"音量を {new} にしました", "VuiClient.SetVolume")
        if action.id == "query_volume":
            code, value = self._vui.GetVolume()
            return _reply(code, f"今の音量は{value}です。", "VuiClient.GetVolume", {"volume": value})
        if action.id == "query_brightness":
            code, value = self._vui.GetBrightness()
            return _reply(code, f"今の明るさは{value}です。", "VuiClient.GetBrightness", {"brightness": value})
        if action.id == "query_obstacle_avoid":
            code, enabled = self._obstacles.SwitchGet()
            label = "オン" if enabled else "オフ"
            return _reply(code, f"障害物回避は{label}です。", "ObstaclesAvoidClient.SwitchGet",
                          {"obstacle_avoid": bool(enabled)})
        if action.id == "query_battery":
            state = read_state(self.timeout_seconds)
            soc = (state.get("lowstate") or {}).get("battery", {}).get("soc")  # type: ignore[union-attr]
            if soc is None:
                return DriverReply(False, "バッテリー状態を取得できませんでした", state)
            return DriverReply(True, f"今のバッテリー残量は{soc}%です。", {"soc": soc})
        if action.id == "query_state":
            return DriverReply(True, "状態を取得しました。", self.state())
        return DriverReply(False, f"未対応のアクションです: {action.id}")

    def _bounded_move(self, p: dict[str, float], should_abort: AbortCheck) -> DriverReply:
        # SportClient.Move is a velocity command: it is re-sent at a fixed tick and
        # always followed by StopMove, even on exceptions or abort.
        deadline = time.monotonic() + p["seconds"]
        aborted = False
        try:
            while time.monotonic() < deadline:
                if should_abort():
                    aborted = True
                    break
                code = self._sport.Move(p["vx"], p["vy"], p["vyaw"])
                if code != 0:
                    return _reply(code, "", "SportClient.Move")
                if not sleep_unless_aborted(MOVE_TICK_SECONDS, should_abort):
                    aborted = True
                    break
        finally:
            stop_code = self._sport.StopMove()
        if stop_code != 0:
            return DriverReply(False, "移動後の停止に失敗しました。リモコン / 非常停止で止めてください。",
                               {"stop_code": stop_code})
        return DriverReply(True, "移動を途中で停止しました" if aborted else "移動しました",
                           {"sdk_method": "Move+StopMove"})


def _reply(code: int, message: str, method: str, data: dict[str, object] | None = None) -> DriverReply:
    payload = {"sdk_method": method, "code": code, **(data or {})}
    if code == 0:
        return DriverReply(True, message, payload)
    return DriverReply(False, f"{method} が失敗しました (code={code})", payload)
