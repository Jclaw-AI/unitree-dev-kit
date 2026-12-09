import pytest

from unitree_dev_kit.robot import parser_for


@pytest.fixture(params=["go2", "r1"])
def parser(request):
    return parser_for(request.param)


@pytest.mark.parametrize("text", ["止まれ", "ストップ！", "今すぐやめて", "Stop!", "緊急停止", "ちょっと待て"])
def test_stop_phrases_win(parser, text):
    assert parser.parse(text).kind == "stop"


@pytest.mark.parametrize("text", ["立たないで", "前に進まないで", "don't go forward"])
def test_negated_actions_become_stop(parser, text):
    assert parser.parse(text).kind == "stop"


def test_motion_only_on_exact_match():
    parser = parser_for("go2")
    assert parser.parse("前に進んで").action == "move"
    assert parser.parse("前に進んでいる気がする").kind == "none"
    assert parser.parse("今日はいい天気ですね").kind == "none"


def test_katakana_hiragana_and_punctuation():
    parser = parser_for("go2")
    assert parser.parse("タッテ。").action == "stand_up"
    assert parser.parse("  Stand Up ").action == "stand_up"


def test_move_params():
    intent = parser_for("go2").parse("右を向いて")
    assert intent.action == "move" and intent.params["vyaw"] < 0


def test_every_phrase_maps_to_known_action():
    from unitree_dev_kit.robot import catalog_for

    for model in ("go2", "r1"):
        catalog = catalog_for(model)
        for phrase, hit in parser_for(model).phrases.items():
            assert hit.action in catalog, (model, phrase)
