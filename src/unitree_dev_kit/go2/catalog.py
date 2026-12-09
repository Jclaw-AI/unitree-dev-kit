"""Go2 action catalog and Japanese / English phrases."""

from __future__ import annotations

from ..actions import MOTION, QUERY, SETTING, ActionSpec
from ..intents import Phrase

MOVE_PARAMS = ("vx", "vy", "vyaw", "seconds")

ACTIONS: dict[str, ActionSpec] = {a.id: a for a in (
    ActionSpec("stop", MOTION, "停止", "Stop moving (StopMove)"),
    ActionSpec("stand_up", MOTION, "立ち上がる", "Stand up (StandUp)", risk="medium"),
    ActionSpec("lie_down", MOTION, "伏せる", "Lie down (StandDown)", risk="medium"),
    ActionSpec("balance_stand", MOTION, "バランス立ち", "Balance stand (BalanceStand)"),
    ActionSpec("recovery_stand", MOTION, "起き上がり", "Recovery stand (RecoveryStand)", risk="medium"),
    ActionSpec("hello", MOTION, "前足で挨拶", "Wave a front paw (Hello)"),
    ActionSpec("stretch", MOTION, "伸び", "Stretch (Stretch)"),
    ActionSpec("dance1", MOTION, "ダンス 1", "Dance routine 1 (Dance1)", risk="medium"),
    ActionSpec("dance2", MOTION, "ダンス 2", "Dance routine 2 (Dance2)", risk="medium"),
    ActionSpec("move", MOTION, "移動", "Walk with bounded velocity and duration (Move + StopMove)",
               risk="high", params=MOVE_PARAMS),
    ActionSpec("obstacle_avoid_on", SETTING, "障害物回避オン", "Enable obstacle avoidance"),
    ActionSpec("obstacle_avoid_off", SETTING, "障害物回避オフ", "Disable obstacle avoidance", confirm=True, risk="medium"),
    ActionSpec("volume_up", SETTING, "音量を上げる", "Volume +1"),
    ActionSpec("volume_down", SETTING, "音量を下げる", "Volume -1"),
    ActionSpec("query_state", QUERY, "状態確認", "Report connection / sport mode"),
    ActionSpec("query_battery", QUERY, "バッテリー確認", "Report battery level"),
    ActionSpec("query_volume", QUERY, "音量確認", "Report speaker volume"),
    ActionSpec("query_brightness", QUERY, "明るさ確認", "Report head light brightness"),
    ActionSpec("query_obstacle_avoid", QUERY, "障害物回避の確認", "Report obstacle avoidance switch"),
)}

_FWD = {"vx": 0.3, "seconds": 2.0}
_BACK = {"vx": -0.2, "seconds": 2.0}
_LEFT = {"vyaw": 0.5, "seconds": 2.0}
_RIGHT = {"vyaw": -0.5, "seconds": 2.0}

PHRASES: dict[str, Phrase] = {
    **{p: Phrase("stand_up") for p in ("立って", "たって", "立ち上がって", "起きて", "stand up")},
    **{p: Phrase("lie_down") for p in ("伏せ", "伏せて", "ふせて", "寝て", "lie down")},
    **{p: Phrase("balance_stand") for p in ("バランス", "その場で立って", "balance")},
    **{p: Phrase("recovery_stand") for p in ("起き上がって", "リカバリー", "recover")},
    **{p: Phrase("hello") for p in ("お手", "こんにちは", "挨拶して", "hello", "say hello")},
    **{p: Phrase("stretch") for p in ("伸びをして", "ストレッチ", "ストレッチして", "stretch")},
    **{p: Phrase("dance1") for p in ("踊って", "ダンス", "ダンスして", "dance")},
    **{p: Phrase("dance2") for p in ("体をひねって", "ダンス2", "dance 2")},
    **{p: Phrase("move", _FWD) for p in ("前に進んで", "前進", "進んで", "go forward", "forward")},
    **{p: Phrase("move", _BACK) for p in ("下がって", "後ろに下がって", "後退", "back", "go back")},
    **{p: Phrase("move", _LEFT) for p in ("左を向いて", "左に回って", "turn left")},
    **{p: Phrase("move", _RIGHT) for p in ("右を向いて", "右に回って", "turn right")},
    **{p: Phrase("obstacle_avoid_on") for p in ("障害物回避オン", "障害物回避をオンにして", "obstacle avoidance on")},
    **{p: Phrase("obstacle_avoid_off") for p in ("障害物回避オフ", "障害物回避をオフにして", "obstacle avoidance off")},
    **{p: Phrase("volume_up") for p in ("音量を上げて", "音量上げて", "volume up")},
    **{p: Phrase("volume_down") for p in ("音量を下げて", "音量下げて", "volume down")},
    **{p: Phrase("query_state") for p in ("今の状態は", "状態は", "今どんな状態", "status")},
    **{p: Phrase("query_battery") for p in ("バッテリーは", "電池残量は", "バッテリー残量を教えて", "battery")},
    **{p: Phrase("query_volume") for p in ("音量は", "今の音量は", "volume")},
    **{p: Phrase("query_brightness") for p in ("明るさは", "今の明るさは", "brightness")},
    **{p: Phrase("query_obstacle_avoid") for p in ("障害物回避は", "障害物回避はオン", "obstacle avoidance")},
}
