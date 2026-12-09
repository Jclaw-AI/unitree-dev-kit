"""Natural-language agent: text -> (rules or LLM) -> proposed action -> SafeController.

Safety contract:

* Stop phrases are detected locally *before* the LLM is called.
* The LLM only proposes ``{"action": ..., "params": ...}``. Unknown actions are
  rejected; parameters are clamped by the controller.
* Confirmation ("はい" / "yes") must come from the human, matched locally. The
  LLM cannot confirm on the user's behalf.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .actions import Result
from .intents import STOP_PHRASES, PhraseParser, normalize
from .llm import LLMClient, LLMError, extract_json
from .safety import SafeController

YES = ("はい", "うん", "お願いします", "どうぞ", "yes", "y", "ok", "okay")
NO = ("いいえ", "いや", "やめとく", "no", "n")


@dataclass
class Turn:
    reply: str
    action: str | None = None
    params: dict[str, object] = field(default_factory=dict)
    result: Result | None = None
    source: str = "rules"  # rules | llm | local

    def to_dict(self) -> dict[str, object]:
        return {"reply": self.reply, "action": self.action, "params": self.params, "source": self.source,
                "result": self.result.to_dict() if self.result else None}


def build_system_prompt(controller: SafeController, model_name: str) -> str:
    lines = []
    for spec in controller.catalog.values():
        params = f" params: {', '.join(spec.params)}" if spec.params else ""
        lines.append(f"- {spec.id} ({spec.kind}, risk={spec.risk}): {spec.ja} / {spec.en}{params}")
    s = controller.safety
    return (
        f"You control a Unitree {model_name.upper()} robot through a safety layer. "
        "Reply in Japanese unless the user writes in another language.\n"
        "Respond with ONE JSON object only: "
        '{"reply": "<short spoken reply>", "action": "<action id or null>", "params": {}}.\n'
        "Use action null for chat or when unsure. Never chain several actions. "
        f"Limits: |vx|<={s.max_linear_speed} m/s, |vy|<={s.max_lateral_speed} m/s, "
        f"|vyaw|<={s.max_yaw_speed} rad/s, seconds<={s.max_move_seconds}. "
        "vx>0 is forward, vyaw>0 turns left.\n"
        "Available actions:\n" + "\n".join(lines)
    )


class Agent:
    def __init__(self, controller: SafeController, parser: PhraseParser, model_name: str,
                 llm: LLMClient | None = None) -> None:
        self.controller = controller
        self.parser = parser
        self.model_name = model_name
        self.llm = llm
        self.pending: tuple[str, dict[str, object]] | None = None
        self._system = build_system_prompt(controller, model_name)
        self._stop = tuple(normalize(p) for p in STOP_PHRASES)

    def handle(self, text: str) -> Turn:
        norm = normalize(text)
        # 1. stop always wins, no network round-trip
        if any(p in norm for p in self._stop):
            self.pending = None
            result = self.controller.stop("voice/text stop")
            return Turn(result.message, "stop", result=result, source="local")
        # 2. answer to a pending confirmation
        if self.pending is not None:
            action, params = self.pending
            if norm in YES:
                self.pending = None
                return self._run(action, params, confirmed=True, source="local")
            self.pending = None
            if norm in NO:
                return Turn("キャンセルしました。", source="local")
        # 3. propose an action
        if self.llm is None:
            intent = self.parser.parse(text)
            if intent.kind == "stop":
                result = self.controller.stop(intent.reason)
                return Turn(result.message, "stop", result=result)
            if intent.kind == "none":
                return Turn("すみません、わかりませんでした。`udk actions` で使える言い方を確認できます。")
            return self._run(intent.action or "", intent.params, confirmed=False, source="rules")
        try:
            raw = self.llm.chat(self._system, text)
            proposal = extract_json(raw)
        except LLMError as exc:
            return Turn(f"LLM エラー: {exc}", source="llm")
        reply = str(proposal.get("reply") or "")
        action = proposal.get("action")
        params = proposal.get("params") if isinstance(proposal.get("params"), dict) else {}
        if not action:
            return Turn(reply or "……", source="llm")
        action = str(action)
        if action not in self.controller.catalog:
            return Turn(f"{reply}（未対応のアクション「{action}」は実行しません）".strip(), source="llm")
        turn = self._run(action, params, confirmed=False, source="llm")
        if reply and turn.result and turn.result.status == "done":
            turn.reply = f"{reply}\n{turn.reply}"
        return turn

    def _run(self, action: str, params: dict[str, object], *, confirmed: bool, source: str) -> Turn:
        result = self.controller.request(action, params, confirmed=confirmed)
        if result.status == "needs_confirmation":
            self.pending = (action, dict(params))
            detail = f" {json.dumps(params, ensure_ascii=False)}" if params else ""
            return Turn(f"{result.message}{detail}（はい / いいえ）", action, params, result, source)
        return Turn(result.message, action, params, result, source)


def describe_image(llm: LLMClient | None, jpeg: bytes, question: str) -> str:
    if llm is None:
        return f"画像を {len(jpeg)} バイト取得しました（LLM 未設定のため内容の説明はしません）。"
    system = "You are the eyes of a robot. Answer briefly in Japanese about what is in the camera image."
    return llm.chat(system, question, image_jpeg=jpeg)
