"""R1 action catalog and Japanese / English phrases.

Only actions that exist in the official ``unitree_sdk2py`` R1 ``LocoClient`` are
listed. ``ZeroTorque`` is intentionally not exposed. ``damp`` is exposed but
marked high risk: in damping mode an unsupported humanoid can fall over.
"""

from __future__ import annotations

from ..actions import MOTION, QUERY, ActionSpec
from ..intents import Phrase

MOVE_PARAMS = ("vx", "vy", "vyaw", "seconds")

ACTIONS: dict[str, ActionSpec] = {a.id: a for a in (
    ActionSpec("stop", MOTION, "停止", "Zero velocity (SetVelocity 0)"),
    ActionSpec("damp", MOTION, "脱力（ダンプ）", "Damping mode (FSM 1) - robot may fall if unsupported",
               risk="high", timeout_seconds=3.0),
    ActionSpec("stand_up", MOTION, "起き上がる", "Lie -> stand (FSM 701)", risk="high", timeout_seconds=20.0),
    ActionSpec("lie_down", MOTION, "横になる", "Stand -> lie (FSM 702)", risk="high", timeout_seconds=20.0),
    ActionSpec("start_locomotion", MOTION, "歩行モード開始", "Enter locomotion mode (FSM 811)",
               risk="high", timeout_seconds=5.0),
    ActionSpec("wave_hand", MOTION, "手を振る", "Wave hand (arm task 0)", risk="medium", timeout_seconds=8.0),
    ActionSpec("wave_hand_turn", MOTION, "振り向いて手を振る", "Turn around and wave (arm task 1)",
               risk="high", timeout_seconds=10.0),
    ActionSpec("shake_hand", MOTION, "握手", "Shake hand (arm task 2 -> 3)", risk="medium",
               params=("seconds",), timeout_seconds=10.0),
    ActionSpec("move", MOTION, "移動", "Walk with bounded velocity and duration (SetVelocity)",
               risk="high", params=MOVE_PARAMS),
    ActionSpec("query_state", QUERY, "状態確認", "Report lowstate summary"),
)}

_FWD = {"vx": 0.2, "seconds": 2.0}
_BACK = {"vx": -0.15, "seconds": 2.0}
_LEFT = {"vyaw": 0.4, "seconds": 2.0}
_RIGHT = {"vyaw": -0.4, "seconds": 2.0}

PHRASES: dict[str, Phrase] = {
    **{p: Phrase("stand_up") for p in ("立って", "起き上がって", "起きて", "stand up")},
    **{p: Phrase("lie_down") for p in ("横になって", "寝て", "lie down")},
    **{p: Phrase("damp") for p in ("脱力", "ダンプ", "damp")},
    **{p: Phrase("start_locomotion") for p in ("歩行モード", "歩く準備", "start walking mode")},
    **{p: Phrase("wave_hand") for p in ("手を振って", "バイバイ", "wave", "wave hand")},
    **{p: Phrase("wave_hand_turn") for p in ("振り向いて手を振って", "turn and wave")},
    **{p: Phrase("shake_hand", {"seconds": 3.0}) for p in ("握手", "握手して", "shake hands")},
    **{p: Phrase("move", _FWD) for p in ("前に進んで", "前進", "進んで", "go forward", "forward")},
    **{p: Phrase("move", _BACK) for p in ("下がって", "後ろに下がって", "後退", "go back", "back")},
    **{p: Phrase("move", _LEFT) for p in ("左を向いて", "turn left")},
    **{p: Phrase("move", _RIGHT) for p in ("右を向いて", "turn right")},
    **{p: Phrase("query_state") for p in ("今の状態は", "状態は", "status")},
}
