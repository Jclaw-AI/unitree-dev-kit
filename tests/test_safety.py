import threading

from unitree_dev_kit.config import SafetyChecklist, SafetyConfig, load_config, with_overrides
from unitree_dev_kit.go2.driver import MockGo2Driver
from unitree_dev_kit.robot import make_controller
from unitree_dev_kit.safety import clamp_motion_params, missing_checklist_items


def go2(**safety_kwargs):
    config = load_config(env={})
    if safety_kwargs:
        from dataclasses import replace
        config = replace(config, safety=replace(config.safety, **safety_kwargs))
    return make_controller(config)


def test_clamp_limits_and_nonfinite():
    safety = SafetyConfig()
    clamped = clamp_motion_params({"vx": 5, "vy": -5, "vyaw": float("nan"), "seconds": 100}, safety)
    assert clamped.params == {"vx": 0.3, "vy": -0.2, "vyaw": 0.0, "seconds": 3.0}
    assert set(clamped.adjusted) == {"vx", "vy", "seconds"}


def test_motion_requires_confirmation():
    c = go2()
    assert c.request("stand_up").status == "needs_confirmation"
    assert c.request("stand_up", confirmed=True).status == "done"


def test_queries_need_no_confirmation():
    assert go2().request("query_battery").status == "done"


def test_move_is_clamped_and_bounded():
    c = go2()
    c.request("stand_up", confirmed=True)
    result = c.request("move", {"vx": 2.0, "seconds": 30}, confirmed=True)
    assert result.status == "done"
    assert result.data["params"]["vx"] == 0.3
    assert result.data["params"]["seconds"] == 3.0
    assert "vx" in result.data["clamped"]
    assert c.driver.log[-1] == "StopMove"  # always followed by stop


def test_estop_latches_until_reset():
    c = go2()
    c.emergency_stop("test")
    blocked = c.request("stand_up", confirmed=True)
    assert blocked.status == "blocked" and blocked.data["reason"] == "estop_engaged"
    assert c.request("query_state").status == "done"  # queries still work
    c.reset_estop()
    assert c.request("stand_up", confirmed=True).status == "done"


def test_stop_is_never_blocked():
    c = go2()
    c.emergency_stop("x")
    assert c.request("stop").status == "stopped"


def test_stop_interrupts_running_move():
    driver = MockGo2Driver(time_scale=1.0)
    c = make_controller(load_config(env={}), driver)
    c.request("stand_up", confirmed=True)
    timer = threading.Timer(0.15, lambda: c.stop("test"))
    timer.start()
    result = c.request("move", {"vx": 0.3, "seconds": 3.0}, confirmed=True)
    timer.join()
    assert result.status == "stopped"
    assert result.data["elapsed_seconds"] < 1.0


class PhysicalMock(MockGo2Driver):
    physical = True


def test_read_only_blocks_writes_on_physical_backend():
    c = make_controller(load_config(env={}), PhysicalMock())
    result = c.request("stand_up", confirmed=True)
    assert result.status == "blocked" and result.data["reason"] == "read_only"
    assert c.request("volume_up").status == "blocked"
    assert c.request("query_volume").status == "done"
    assert c.request("stop").status == "stopped"


def test_checklist_required_for_r1_on_physical_backend():
    from dataclasses import replace

    from unitree_dev_kit.r1.driver import MockR1Driver

    class PhysicalR1(MockR1Driver):
        physical = True

    config = with_overrides(load_config(env={}), model="r1")
    config = replace(config, safety=replace(config.safety, read_only=False))
    c = make_controller(config, PhysicalR1())
    result = c.request("wave_hand", confirmed=True)
    assert result.status == "blocked" and result.data["reason"] == "checklist"
    assert "hard_estop_verified" in result.data["missing"]

    ready = SafetyChecklist(onsite_people=2, hard_estop_verified=True, independent_estop_operator=True,
                            test_area_isolated=True, support_or_harness_ready=True, battery_checked=True)
    config = replace(config, safety=replace(config.safety, checklist=ready))
    assert missing_checklist_items(config.safety) == ()
    c = make_controller(config, PhysicalR1())
    c.request("stand_up", confirmed=True)
    assert c.request("wave_hand", confirmed=True).status == "done"


def test_driver_exception_triggers_stop():
    class Boom(MockGo2Driver):
        def _do_hello(self, _p, _a):
            raise RuntimeError("dds timeout")

    c = make_controller(load_config(env={}), Boom())
    result = c.request("hello", confirmed=True)
    assert result.status == "failed"
    assert c.driver.log[-1] == "StopMove"


def test_unknown_action():
    assert go2().request("backflip", confirmed=True).status == "failed"
