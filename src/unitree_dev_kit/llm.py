"""Minimal OpenAI / Anthropic compatible client (stdlib only).

The endpoint is configurable. APIRouter (https://apirouter.jp) is the default
recommendation, but any compatible ``base_url`` works: OpenAI, Anthropic,
a local server (Ollama / vLLM / LM Studio), etc.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from collections.abc import Callable

from .config import LLMConfig

Transport = Callable[[str, dict[str, str], dict[str, object], float], dict[str, object]]


class LLMError(RuntimeError):
    pass


def http_post_json(url: str, headers: dict[str, str], payload: dict[str, object], timeout: float) -> dict[str, object]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise LLMError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise LLMError(f"connection failed: {exc.reason}") from exc


class LLMClient:
    def __init__(self, config: LLMConfig, *, transport: Transport | None = None, api_key: str | None = None):
        if config.provider not in ("openai", "anthropic"):
            raise ValueError("LLMClient needs provider 'openai' or 'anthropic'")
        self.config = config
        self.provider = config.provider
        self.base_url = config.resolved_base_url()
        self.model = config.resolved_model()
        self.api_key = api_key if api_key is not None else config.resolved_api_key()
        self._post = transport or http_post_json
        if not self.api_key:
            env = config.api_key_env or ("ANTHROPIC_API_KEY" if self.provider == "anthropic" else "OPENAI_API_KEY")
            raise LLMError(f"API key is not set. Set {env} (see .env.example).")

    def chat(self, system: str, user: str, *, image_jpeg: bytes | None = None, max_tokens: int = 400) -> str:
        if self.provider == "anthropic":
            content: list[dict[str, object]] = []
            if image_jpeg is not None:
                content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                            "data": base64.b64encode(image_jpeg).decode()}})
            content.append({"type": "text", "text": user})
            data = self._post(
                f"{self.base_url}/v1/messages",
                {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                {"model": self.model, "max_tokens": max_tokens, "system": system,
                 "messages": [{"role": "user", "content": content}]},
                self.config.timeout_seconds,
            )
            parts = data.get("content") or []
            return "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()

        user_content: object = user
        if image_jpeg is not None:
            url = "data:image/jpeg;base64," + base64.b64encode(image_jpeg).decode()
            user_content = [{"type": "text", "text": user}, {"type": "image_url", "image_url": {"url": url}}]
        data = self._post(
            f"{self.base_url}/chat/completions",
            {"Authorization": f"Bearer {self.api_key}"},
            {"model": self.model, "max_tokens": max_tokens,
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user_content}]},
            self.config.timeout_seconds,
        )
        try:
            return str(data["choices"][0]["message"]["content"] or "").strip()  # type: ignore[index]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"unexpected response: {str(data)[:200]}") from exc


def extract_json(text: str) -> dict[str, object]:
    """Pull the first JSON object out of a model reply (tolerates ```json fences)."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise LLMError("model reply did not contain JSON")
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(value, dict):
        raise LLMError("model JSON must be an object")
    return value
