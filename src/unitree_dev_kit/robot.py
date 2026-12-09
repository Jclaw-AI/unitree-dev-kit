"""Factory: build a :class:`SafeController` for the configured robot / backend."""

from __future__ import annotations

from .actions import ActionSpec
from .config import Config, effective_network
from .intents import PhraseParser
from .safety import SafeController


def catalog_for(model: str) -> dict[str, ActionSpec]:
    if model == "go2":
        from .go2.catalog import ACTIONS
    else:
        from .r1.catalog import ACTIONS
    return ACTIONS


def parser_for(model: str) -> PhraseParser:
    if model == "go2":
        from .go2.catalog import PHRASES
    else:
        from .r1.catalog import PHRASES
    return PhraseParser(PHRASES)


def make_driver(config: Config):
    model, backend = config.robot.model, config.robot.backend
    if backend == "mock":
        if model == "go2":
            from .go2.driver import MockGo2Driver
            return MockGo2Driver()
        from .r1.driver import MockR1Driver
        return MockR1Driver()
    iface, domain = effective_network(config)
    timeout = config.robot.command_timeout_seconds
    if model == "go2":
        from .go2.driver import SdkGo2Driver
        return SdkGo2Driver(iface, domain, timeout, backend=backend)
    from .r1.driver import SdkR1Driver
    return SdkR1Driver(iface, domain, timeout, backend=backend)


def make_controller(config: Config, driver=None) -> SafeController:
    driver = driver or make_driver(config)
    # Humanoids always require the operator checklist on real hardware.
    return SafeController(driver, catalog_for(config.robot.model), config.safety,
                          checklist_required=config.robot.model == "r1")
