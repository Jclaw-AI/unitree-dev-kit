"""Configuration: TOML file + environment overrides.

Every robot address, network interface and API endpoint lives here (or in the
environment). Nothing robot- or site-specific is hard-coded in the package.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

ROBOT_MODELS = ("go2", "r1")
BACKENDS = ("mock", "sim", "sdk")
LLM_PROVIDERS = ("rules", "openai", "anthropic")

# APIRouter is the default recommendation, but any OpenAI / Anthropic compatible
# endpoint works. Override with OPENAI_BASE_URL / ANTHROPIC_BASE_URL.
DEFAULT_OPENAI_BASE_URL = "https://apirouter.jp/v1"
DEFAULT_ANTHROPIC_BASE_URL = "https://apirouter.jp"
DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
DEFAULT_ANTHROPIC_MODEL = "claude-haiku-4-5"

# unitree_mujoco publishes on the loopback interface with DDS domain 1 by default.
SIM_DEFAULT_INTERFACE = "lo"
SIM_DEFAULT_DOMAIN_ID = 1


@dataclass(frozen=True)
class RobotConfig:
    model: str = "go2"
    backend: str = "mock"
    network_interface: str = "eth0"
    domain_id: int = 0
    command_timeout_seconds: float = 3.0


@dataclass(frozen=True)
class SafetyChecklist:
    """Operator-confirmed preconditions for motion on real hardware.

    These cannot be measured by software. The operator states them in the
    config file before a session; motion on the ``sdk`` backend stays blocked
    until every item is satisfied (R1 always, Go2 when ``require_checklist``).
    """

    onsite_people: int = 1
    hard_estop_verified: bool = False
    independent_estop_operator: bool = False
    test_area_isolated: bool = False
    support_or_harness_ready: bool = False
    battery_checked: bool = False


@dataclass(frozen=True)
class SafetyConfig:
    read_only: bool = True
    require_confirmation: bool = True
    require_checklist: bool = False
    max_linear_speed: float = 0.3
    max_lateral_speed: float = 0.2
    max_yaw_speed: float = 0.5
    max_move_seconds: float = 3.0
    min_onsite_people: int = 2
    checklist: SafetyChecklist = field(default_factory=SafetyChecklist)


@dataclass(frozen=True)
class LLMConfig:
    provider: str = "rules"
    model: str = ""
    base_url: str = ""
    api_key_env: str = ""
    timeout_seconds: float = 30.0
    language: str = "ja"

    def resolved_base_url(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/")
        if self.provider == "anthropic":
            return os.getenv("ANTHROPIC_BASE_URL", DEFAULT_ANTHROPIC_BASE_URL).rstrip("/")
        return os.getenv("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL).rstrip("/")

    def resolved_model(self) -> str:
        if self.model:
            return self.model
        if self.provider == "anthropic":
            return DEFAULT_ANTHROPIC_MODEL
        return DEFAULT_OPENAI_MODEL

    def resolved_api_key(self) -> str:
        env = self.api_key_env or ("ANTHROPIC_API_KEY" if self.provider == "anthropic" else "OPENAI_API_KEY")
        return os.getenv(env, "")


@dataclass(frozen=True)
class Config:
    robot: RobotConfig = field(default_factory=RobotConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    source_path: str | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def load_config(path: str | Path | None = None, *, env: dict[str, str] | None = None) -> Config:
    """Load config from ``path`` (optional) and apply ``UDK_*`` env overrides."""
    env = dict(os.environ if env is None else env)
    data: dict[str, object] = {}
    source: str | None = None
    if path is None and env.get("UDK_CONFIG"):
        path = env["UDK_CONFIG"]
    if path is not None:
        resolved = Path(path).expanduser()
        with resolved.open("rb") as handle:
            data = tomllib.load(handle)
        source = str(resolved)

    robot = _build(RobotConfig, _section(data, "robot"))
    safety_raw = dict(_section(data, "safety"))
    checklist = _build(SafetyChecklist, _section(safety_raw, "checklist"))
    safety_raw.pop("checklist", None)
    safety = _build(SafetyConfig, safety_raw)
    safety = replace(safety, checklist=checklist)
    llm = _build(LLMConfig, _section(data, "llm"))

    robot = _apply_env(robot, env, {
        "UDK_ROBOT_MODEL": "model",
        "UDK_BACKEND": "backend",
        "UDK_NETWORK_INTERFACE": "network_interface",
        "UDK_DOMAIN_ID": "domain_id",
    })
    llm = _apply_env(llm, env, {
        "UDK_LLM_PROVIDER": "provider",
        "UDK_LLM_MODEL": "model",
        "UDK_LLM_BASE_URL": "base_url",
    })
    config = Config(robot=robot, safety=safety, llm=llm, source_path=source)
    validate_config(config)
    return config


def with_overrides(config: Config, **robot_fields: object) -> Config:
    """Return a copy with robot fields replaced (ignores ``None`` values)."""
    updates = {k: v for k, v in robot_fields.items() if v is not None}
    if not updates:
        return config
    new = replace(config, robot=replace(config.robot, **updates))
    validate_config(new)
    return new


def effective_network(config: Config) -> tuple[str, int]:
    """Interface and DDS domain actually used (``sim`` defaults to loopback)."""
    robot = config.robot
    if robot.backend == "sim":
        iface = robot.network_interface if robot.network_interface != RobotConfig.network_interface else SIM_DEFAULT_INTERFACE
        domain = robot.domain_id if robot.domain_id != RobotConfig.domain_id else SIM_DEFAULT_DOMAIN_ID
        return iface, domain
    return robot.network_interface, robot.domain_id


def validate_config(config: Config) -> None:
    robot, safety, llm = config.robot, config.safety, config.llm
    if robot.model not in ROBOT_MODELS:
        raise ValueError(f"robot.model must be one of {ROBOT_MODELS}, got {robot.model!r}")
    if robot.backend not in BACKENDS:
        raise ValueError(f"robot.backend must be one of {BACKENDS}, got {robot.backend!r}")
    if not robot.network_interface.strip():
        raise ValueError("robot.network_interface must not be empty")
    if robot.domain_id < 0:
        raise ValueError("robot.domain_id must be >= 0")
    if robot.command_timeout_seconds <= 0:
        raise ValueError("robot.command_timeout_seconds must be > 0")
    for name in ("max_linear_speed", "max_lateral_speed", "max_yaw_speed", "max_move_seconds"):
        value = getattr(safety, name)
        if value <= 0:
            raise ValueError(f"safety.{name} must be > 0")
    # Hard ceilings: the kit refuses configs that look like typos for dangerous values.
    if safety.max_linear_speed > 1.0 or safety.max_lateral_speed > 1.0:
        raise ValueError("safety speed limits above 1.0 m/s are not allowed by this kit")
    if safety.max_yaw_speed > 1.5:
        raise ValueError("safety.max_yaw_speed above 1.5 rad/s is not allowed by this kit")
    if safety.max_move_seconds > 10.0:
        raise ValueError("safety.max_move_seconds above 10 s is not allowed by this kit")
    if llm.provider not in LLM_PROVIDERS:
        raise ValueError(f"llm.provider must be one of {LLM_PROVIDERS}, got {llm.provider!r}")


def _section(data: dict[str, object], key: str) -> dict[str, object]:
    value = data.get(key, {})
    if not isinstance(value, dict):
        raise ValueError(f"[{key}] must be a table")
    return value


def _build(cls, raw: dict[str, object]):
    known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
    unknown = set(raw) - known
    if unknown:
        raise ValueError(f"unknown keys for {cls.__name__}: {sorted(unknown)}")
    defaults = cls()
    kwargs = {}
    for key, value in raw.items():
        default = getattr(defaults, key)
        kwargs[key] = _coerce(key, value, default)
    return cls(**kwargs)


def _coerce(key: str, value: object, default: object) -> object:
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise ValueError(f"'{key}' must be a boolean")
        return value
    if isinstance(default, int):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"'{key}' must be an integer")
        return value
    if isinstance(default, float):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"'{key}' must be a number")
        return float(value)
    if isinstance(default, str):
        if not isinstance(value, str):
            raise ValueError(f"'{key}' must be a string")
        return value
    return value


def _apply_env(obj, env: dict[str, str], mapping: dict[str, str]):
    updates: dict[str, object] = {}
    for env_key, field_name in mapping.items():
        raw = env.get(env_key)
        if raw is None or raw == "":
            continue
        default = getattr(obj, field_name)
        updates[field_name] = int(raw) if isinstance(default, int) and not isinstance(default, bool) else raw
    return replace(obj, **updates) if updates else obj
