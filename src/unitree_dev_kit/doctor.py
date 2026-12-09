"""Environment checks: Python, official SDK, network interface, config, LLM settings."""

from __future__ import annotations

import importlib.util
import socket
import sys

from .config import Config, effective_network


def run_checks(config: Config) -> list[dict[str, object]]:
    checks: list[dict[str, object]] = []

    def add(name: str, ok: bool, detail: str, required: bool = True) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail, "required": required})

    add("python>=3.11", sys.version_info >= (3, 11), sys.version.split()[0])
    needs_sdk = config.robot.backend in ("sdk", "sim")
    sdk = importlib.util.find_spec("unitree_sdk2py") is not None
    add("unitree_sdk2py", sdk, "installed" if sdk else "not installed (mock backend works without it)", needs_sdk)
    dds = importlib.util.find_spec("cyclonedds") is not None
    add("cyclonedds", dds, "installed" if dds else "not installed", needs_sdk)
    iface, domain = effective_network(config)
    names = _interfaces()
    if names is None:
        add("network_interface", True, f"{iface} (could not list interfaces on this OS)", False)
    else:
        add("network_interface", iface in names, f"{iface} / DDS domain {domain}", needs_sdk)
    safety = config.safety
    add("safety", True, (f"read_only={safety.read_only} confirm={safety.require_confirmation} "
                         f"vx<={safety.max_linear_speed} vyaw<={safety.max_yaw_speed} t<={safety.max_move_seconds}s"),
        False)
    llm = config.llm
    if llm.provider == "rules":
        add("llm", True, "rules (offline, no API key needed)", False)
    else:
        key = bool(llm.resolved_api_key())
        add("llm", key, f"{llm.provider} {llm.resolved_model()} @ {llm.resolved_base_url()} "
                        f"(api key {'set' if key else 'missing'})")
    return checks


def _interfaces() -> list[str] | None:
    try:
        return [name for _, name in socket.if_nameindex()]
    except (AttributeError, OSError):
        return None
