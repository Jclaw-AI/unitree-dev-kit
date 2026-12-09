import json

from unitree_dev_kit.agent import Agent, build_system_prompt
from unitree_dev_kit.config import LLMConfig, load_config
from unitree_dev_kit.llm import LLMClient, extract_json
from unitree_dev_kit.robot import make_controller, parser_for


def make_agent(llm=None, model="go2"):
    from unitree_dev_kit.config import with_overrides

    config = with_overrides(load_config(env={}), model=model)
    controller = make_controller(config)
    return Agent(controller, parser_for(model), model, llm)


def test_rules_agent_confirmation_flow():
    agent = make_agent()
    turn = agent.handle("立って")
    assert turn.result.status == "needs_confirmation"
    turn = agent.handle("はい")
    assert turn.result.status == "done"
    assert agent.controller.driver.posture == "standing"


def test_rules_agent_cancel():
    agent = make_agent()
    agent.handle("立って")
    assert agent.handle("いいえ").reply == "キャンセルしました。"
    assert agent.controller.driver.posture == "lying"


def test_rules_agent_unknown():
    assert make_agent().handle("今日の天気は？").action is None


class ScriptedLLM:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def chat(self, system, user, **_):
        self.calls += 1
        return self.replies.pop(0)


def test_stop_never_reaches_llm():
    llm = ScriptedLLM()
    turn = make_agent(llm).handle("止まって！")
    assert turn.action == "stop" and llm.calls == 0


def test_llm_proposal_goes_through_safety():
    llm = ScriptedLLM('```json\n{"reply": "前に歩きます", "action": "move", "params": {"vx": 9, "seconds": 99}}\n```')
    agent = make_agent(llm)
    agent.controller.request("stand_up", confirmed=True)
    turn = agent.handle("全力で走って")
    assert turn.result.status == "needs_confirmation"  # LLM cannot self-confirm
    turn = agent.handle("はい")
    assert turn.result.status == "done"
    assert turn.result.data["params"]["vx"] == 0.3 and turn.result.data["params"]["seconds"] == 3.0


def test_llm_unknown_action_is_rejected():
    llm = ScriptedLLM('{"reply": "バク転します", "action": "backflip", "params": {}}')
    turn = make_agent(llm).handle("バク転して")
    assert turn.result is None and "backflip" in turn.reply


def test_llm_chat_only():
    llm = ScriptedLLM('{"reply": "こんにちは！", "action": null}')
    assert make_agent(llm).handle("こんにちは").reply == "こんにちは！"


def test_system_prompt_lists_actions_and_limits():
    agent = make_agent(model="r1")
    prompt = build_system_prompt(agent.controller, "r1")
    assert "wave_hand" in prompt and "0.3" in prompt


def test_openai_and_anthropic_payloads():
    seen = []

    def transport(url, headers, payload, timeout):
        seen.append((url, headers, payload))
        if url.endswith("/v1/messages"):
            return {"content": [{"type": "text", "text": "ok-anthropic"}]}
        return {"choices": [{"message": {"content": "ok-openai"}}]}

    openai = LLMClient(LLMConfig(provider="openai", base_url="https://example.test/v1"), transport=transport,
                       api_key="k")
    assert openai.chat("sys", "hi", image_jpeg=b"\xff\xd8") == "ok-openai"
    anthropic = LLMClient(LLMConfig(provider="anthropic", base_url="https://example.test"), transport=transport,
                          api_key="k")
    assert anthropic.chat("sys", "hi") == "ok-anthropic"
    assert seen[0][0] == "https://example.test/v1/chat/completions"
    assert seen[0][1]["Authorization"] == "Bearer k"
    assert seen[0][2]["messages"][1]["content"][1]["type"] == "image_url"
    assert seen[1][0] == "https://example.test/v1/messages"
    assert seen[1][1]["x-api-key"] == "k"


def test_missing_api_key_is_clear(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    try:
        LLMClient(LLMConfig(provider="openai"))
    except RuntimeError as exc:
        assert "OPENAI_API_KEY" in str(exc)
    else:
        raise AssertionError("expected error")


def test_extract_json():
    assert extract_json('noise {"a": 1} tail') == {"a": 1}
    assert json.dumps(extract_json('{"reply": "x", "action": null}'))
