"""Rule-based Japanese / English command parser (works fully offline).

Rules, in priority order:

1. Any stop phrase anywhere in the text -> ``stop`` (highest priority).
2. A known action phrase combined with a negation ("立たないで", "don't") -> ``stop``.
3. Exact match (after normalisation) against the phrase table -> that action.
   Motion phrases are matched exactly on purpose: everyday sentences such as
   「前に進んでいる気がする」 must not trigger motion.
"""

from __future__ import annotations

from dataclasses import dataclass, field

STOP_PHRASES = (
    "止まれ", "とまれ", "止まって", "とまって", "ストップ", "停止", "緊急停止",
    "やめて", "やめろ", "待て", "まって", "中止", "キャンセル",
    "stop", "halt", "freeze", "abort",
)
NEGATIONS = ("ないで", "するな", "禁止", "しなくていい", "don't", "do not", "never")

_NORMALIZE = str.maketrans({
    "　": " ", "。": "", "！": "", "？": "", "!": "", "?": "", ".": "", ",": "", "、": "", "〜": "", "~": "",
})


@dataclass(frozen=True)
class Phrase:
    action: str
    params: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Intent:
    kind: str  # stop | action | none
    action: str | None = None
    params: dict[str, float] = field(default_factory=dict)
    reason: str = ""


def normalize(text: str) -> str:
    out = []
    for char in text.translate(_NORMALIZE).strip().casefold():
        # katakana -> hiragana so 「タッテ」 and 「たって」 match the same entry
        out.append(chr(ord(char) - 0x60) if "ァ" <= char <= "ヶ" else char)
    return " ".join("".join(out).split())


class PhraseParser:
    def __init__(self, phrases: dict[str, Phrase]):
        self._originals = dict(phrases)
        self._table = {normalize(k): v for k, v in phrases.items()}
        self._stop = tuple(normalize(p) for p in STOP_PHRASES)
        self._negations = tuple(normalize(n) for n in NEGATIONS)
        # stems used to detect "action + negation", e.g. 「立たないで」 -> stem 「立」
        self._stems = tuple(sorted({k[:1] if not k.isascii() else k.split()[0] for k in self._table}, key=len, reverse=True))

    @property
    def phrases(self) -> dict[str, Phrase]:
        return dict(self._originals)

    def parse(self, text: str) -> Intent:
        norm = normalize(text)
        if not norm:
            return Intent("none", reason="empty")
        if any(p in norm for p in self._stop):
            return Intent("stop", "stop", reason="stop_phrase")
        if any(n in norm for n in self._negations) and any(s and s in norm for s in self._stems):
            return Intent("stop", "stop", reason="negated_action")
        hit = self._table.get(norm)
        if hit is not None:
            return Intent("action", hit.action, dict(hit.params))
        return Intent("none", reason="no_match")
