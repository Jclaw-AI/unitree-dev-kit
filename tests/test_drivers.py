from fakes import FakeLoco, FakeSport

from unitree_dev_kit.actions import sleep_unless_aborted
from unitree_dev_kit.go2.catalog import ACTIONS as GO2
from unitree_dev_kit.go2.driver import MockGo2Driver, SdkGo2Driver
from unitree_dev_kit.r1.catalog import ACTIONS as R1
from unitree_dev_kit.r1.driver import MockR1Driver, SdkR1Driver

NEVER = lambda: False


def test_mock_go2_requires_standing_before_move():
    d = MockGo2Driver()
    assert not d.perform(GO2["move"], {"vx": 0.3, "vy": 0, "vyaw": 0, "seconds": 1}, NEVER).ok
    d.perform(GO2["stand_up"], {}, NEVER)
    assert d.perform(GO2["move"], {"vx": 0.3, "vy": 0, "vyaw": 0, "seconds": 1}, NEVER).ok
    assert abs(d.state()["position"][0] - 0.3) < 1e-6


def test_mock_every_catalog_action_is_handled():
    for driver, catalog in ((MockGo2Driver(), GO2), (MockR1Driver(), R1)):
        for spec in catalog.values():
            if spec.id == "stop":
                continue
            reply = driver.perform(spec, {"vx": 0, "vy": 0, "vyaw": 0, "seconds": 0.1}, NEVER)
            assert "未実装" not in reply.message, spec.id


def test_sdk_go2_move_always_sends_stop():
    d = SdkGo2Driver("lo")
    d._sport = FakeSport()
    calls = iter([False, False, True])
    reply = d.perform(GO2["move"], {"vx": 0.2, "vy": 0.0, "vyaw": 0.0, "seconds": 5.0}, lambda: next(calls, True))
    assert reply.ok
    names = [c[0] for c in d._sport.calls]
    assert names[-1] == "StopMove"
    assert "Move" in names


def test_sdk_go2_reports_failure_code():
    d = SdkGo2Driver("lo")
    d._sport = FakeSport(fail={"StandUp"})
    reply = d.perform(GO2["stand_up"], {}, NEVER)
    assert not reply.ok and reply.data["code"] == 1


def test_sdk_r1_mapping():
    d = SdkR1Driver("lo")
    d._loco = FakeLoco()
    d.perform(R1["stand_up"], {}, NEVER)
    d.perform(R1["wave_hand"], {}, NEVER)
    d.perform(R1["shake_hand"], {"seconds": 0.01}, NEVER)
    d.perform(R1["move"], {"vx": 0.2, "vy": 0.0, "vyaw": 0.0, "seconds": 0.01}, NEVER)
    assert d._loco.calls == [
        ("SetFsmId", 701),
        ("SetTaskId", 0),
        ("SetTaskId", 2), ("SetTaskId", 3),
        ("SetVelocity", (0.2, 0.0, 0.0, 0.01)),
        ("SetVelocity", (0.0, 0.0, 0.0, 1.0)),
    ]


def test_sdk_drivers_refuse_when_not_connected():
    assert not SdkGo2Driver("lo").perform(GO2["stand_up"], {}, NEVER).ok
    assert not SdkR1Driver("lo").stop().ok


def test_sim_backend_is_not_physical():
    assert SdkGo2Driver("lo", backend="sim").physical is False
    assert SdkR1Driver("eth0", backend="sdk").physical is True


def test_sleep_unless_aborted():
    slept = []
    assert sleep_unless_aborted(0.2, NEVER, tick=0.1, sleep=slept.append)
    assert slept == [0.1, 0.1]
    assert not sleep_unless_aborted(1.0, lambda: True, sleep=slept.append)
