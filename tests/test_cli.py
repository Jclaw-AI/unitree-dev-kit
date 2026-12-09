import json

from unitree_dev_kit.cli import main


def run(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_config_and_actions(capsys, monkeypatch):
    monkeypatch.delenv("UDK_CONFIG", raising=False)
    code, out = run(capsys, "config", "--json")
    assert code == 0 and json.loads(out)["robot"]["backend"] == "mock"
    code, out = run(capsys, "actions", "--robot", "r1", "--json")
    assert code == 0 and any(a["id"] == "shake_hand" for a in json.loads(out)["actions"])


def test_do_and_say_with_mock(capsys):
    code, out = run(capsys, "do", "stand_up", "--yes", "--json")
    assert code == 0 and json.loads(out)["status"] == "done"
    code, out = run(capsys, "say", "バッテリーは", "--json")
    assert code == 0 and "バッテリー" in json.loads(out)["reply"]
    code, out = run(capsys, "say", "立って", "--yes", "--json")
    assert code == 0 and json.loads(out)["result"]["status"] == "done"


def test_motion_without_yes_is_not_executed(capsys):
    code, out = run(capsys, "do", "stand_up", "--json")
    assert code == 1 and json.loads(out)["status"] == "needs_confirmation"


def test_stop_state_look_doctor(capsys, tmp_path):
    assert run(capsys, "stop")[0] == 0
    code, out = run(capsys, "state", "--json")
    assert json.loads(out)["posture"] == "lying"
    jpg = tmp_path / "x.jpg"
    code, out = run(capsys, "look", "--save", str(jpg))
    assert code == 0 and jpg.read_bytes()[:2] == b"\xff\xd8"
    code, out = run(capsys, "doctor", "--json")
    assert code == 0  # mock backend: SDK is optional


def test_bad_config_exit_code(capsys, tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text("[safety]\nmax_yaw_speed = 9.0\n")
    assert main(["config", "-c", str(bad)]) == 2
