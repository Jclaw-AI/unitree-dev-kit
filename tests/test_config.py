import pytest

from unitree_dev_kit.config import DEFAULT_OPENAI_BASE_URL, LLMConfig, effective_network, load_config, with_overrides

ROOT_EXAMPLE = __import__("pathlib").Path(__file__).resolve().parents[1] / "config" / "robot.example.toml"


def test_defaults_are_safe():
    config = load_config(env={})
    assert config.robot.backend == "mock"
    assert config.safety.read_only is True
    assert config.safety.require_confirmation is True
    assert config.llm.provider == "rules"


def test_example_config_loads():
    config = load_config(ROOT_EXAMPLE, env={})
    assert config.robot.model == "go2"
    assert config.safety.checklist.hard_estop_verified is False


def test_env_overrides(tmp_path):
    config = load_config(env={"UDK_ROBOT_MODEL": "r1", "UDK_BACKEND": "sdk", "UDK_NETWORK_INTERFACE": "enp3s0",
                              "UDK_DOMAIN_ID": "2"})
    assert (config.robot.model, config.robot.backend, config.robot.network_interface, config.robot.domain_id) == (
        "r1", "sdk", "enp3s0", 2)


@pytest.mark.parametrize("snippet", [
    "[safety]\nmax_linear_speed = 3.0\n",
    "[safety]\nmax_move_seconds = 60.0\n",
    "[robot]\nbackend = 'real'\n",
    "[robot]\nunknown_key = 1\n",
    "[safety]\nread_only = 'no'\n",
])
def test_rejects_bad_config(tmp_path, snippet):
    path = tmp_path / "bad.toml"
    path.write_text(snippet)
    with pytest.raises(ValueError):
        load_config(path, env={})


def test_sim_uses_loopback_defaults():
    config = with_overrides(load_config(env={}), backend="sim")
    assert effective_network(config) == ("lo", 1)


def test_llm_defaults_to_apirouter(monkeypatch):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert LLMConfig(provider="openai").resolved_base_url() == DEFAULT_OPENAI_BASE_URL
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:11434/v1/")
    assert LLMConfig(provider="openai").resolved_base_url() == "http://localhost:11434/v1"
