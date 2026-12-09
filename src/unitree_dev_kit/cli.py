"""``udk`` command line interface."""

from __future__ import annotations

import argparse
import json
import signal
import sys
from collections.abc import Sequence

from . import __version__
from .agent import Agent, describe_image
from .config import Config, load_config, with_overrides
from .doctor import run_checks
from .llm import LLMClient, LLMError
from .robot import make_controller, parser_for

DISCLAIMER = "unitree-dev-kit は非公式プロジェクトで、Unitree Robotics とは関係ありません。"


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", "-c", help="TOML config (default: $UDK_CONFIG or built-in safe defaults)")
    common.add_argument("--robot", choices=("go2", "r1"), help="override robot.model")
    common.add_argument("--backend", choices=("mock", "sim", "sdk"), help="override robot.backend")
    common.add_argument("--iface", help="override robot.network_interface")
    common.add_argument("--json", action="store_true", help="print JSON")

    parser = argparse.ArgumentParser(prog="udk", description=f"Unofficial Unitree Go2 / R1 dev kit. {DISCLAIMER}")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("config", parents=[common], help="show the effective config")
    sub.add_parser("doctor", parents=[common], help="check Python, SDK, network and API settings")
    sub.add_parser("actions", parents=[common], help="list actions and example phrases")
    sub.add_parser("state", parents=[common], help="read robot state (read-only)")
    sub.add_parser("stop", parents=[common], help="send stop (zero velocity) right now")

    do = sub.add_parser("do", parents=[common], help="run one action by id")
    do.add_argument("action")
    do.add_argument("--vx", type=float)
    do.add_argument("--vy", type=float)
    do.add_argument("--vyaw", type=float)
    do.add_argument("--seconds", type=float)
    do.add_argument("--yes", "-y", action="store_true", help="confirm motion without prompting")

    say = sub.add_parser("say", parents=[common], help="one Japanese / English command (rule-based or LLM)")
    say.add_argument("text")
    say.add_argument("--yes", "-y", action="store_true", help="confirm motion without prompting")
    say.add_argument("--llm", action="store_true", help="use the configured LLM instead of rules")

    chat = sub.add_parser("chat", parents=[common], help="interactive session (Ctrl+C = stop)")
    chat.add_argument("--llm", action="store_true", help="use the configured LLM instead of rules")

    look = sub.add_parser("look", parents=[common], help="camera snapshot + vision question (Go2)")
    look.add_argument("question", nargs="?", default="何が見えますか？")
    look.add_argument("--save", help="save the JPEG to this path")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = with_overrides(load_config(args.config), model=args.robot, backend=args.backend,
                                network_interface=args.iface)
    except (OSError, ValueError) as exc:
        print(f"設定エラー: {exc}", file=sys.stderr)
        return 2

    if args.command == "config":
        return _print(args, config.to_dict(), _format_config(config))
    if args.command == "doctor":
        checks = run_checks(config)
        lines = [f"{'OK ' if c['ok'] else ('NG ' if c['required'] else '-- ')} {c['name']}: {c['detail']}"
                 for c in checks]
        _print(args, {"checks": checks}, "\n".join(lines))
        return 0 if all(c["ok"] or not c["required"] for c in checks) else 1

    controller = make_controller(config)
    if args.command == "actions":
        parser = parser_for(config.robot.model)
        by_action: dict[str, list[str]] = {}
        for phrase, hit in parser.phrases.items():
            by_action.setdefault(hit.action, []).append(phrase)
        rows = [{"id": s.id, "kind": s.kind, "risk": s.risk, "ja": s.ja, "en": s.en,
                 "params": list(s.params), "phrases": by_action.get(s.id, [])} for s in controller.catalog.values()]
        text = "\n".join(f"{r['id']:<22} {r['kind']:<8} {r['ja']}  例: {' / '.join(r['phrases'][:3])}" for r in rows)
        return _print(args, {"robot": config.robot.model, "actions": rows}, text)

    try:
        controller.driver.connect()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    _install_sigint(controller)
    try:
        return _run(args, config, controller)
    finally:
        controller.driver.close()


def _run(args, config: Config, controller) -> int:
    if args.command == "state":
        return _print(args, controller.driver.state(), json.dumps(controller.driver.state(), ensure_ascii=False, indent=2))
    if args.command == "stop":
        result = controller.stop("cli")
        return _print(args, result.to_dict(), result.message, ok=result.ok)
    if args.command == "do":
        params = {k: getattr(args, k) for k in ("vx", "vy", "vyaw", "seconds") if getattr(args, k) is not None}
        result = controller.request(args.action, params, confirmed=args.yes)
        if result.status == "needs_confirmation" and _ask(result.message):
            result = controller.request(args.action, params, confirmed=True)
        return _print(args, result.to_dict(), _format_result(result), ok=result.ok)

    llm = _make_llm(config) if getattr(args, "llm", False) else None
    if getattr(args, "llm", False) and llm is None:
        return 1
    agent = Agent(controller, parser_for(config.robot.model), config.robot.model, llm)
    if args.command == "say":
        turn = agent.handle(args.text)
        if agent.pending is not None and (args.yes or _ask(turn.reply)):
            turn = agent.handle("はい")
        ok = turn.result.ok if turn.result else True
        return _print(args, turn.to_dict(), turn.reply, ok=ok)
    if args.command == "chat":
        print(f"[{config.robot.model} / {config.robot.backend}] 話しかけてください。「止まれ」で停止、Ctrl+C で停止、空行で終了。")
        while True:
            try:
                text = input("> ").strip()
            except EOFError:
                break
            if not text:
                break
            print(agent.handle(text).reply)
        return 0
    if args.command == "look":
        try:
            jpeg = controller.driver.snapshot()
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if args.save:
            with open(args.save, "wb") as handle:
                handle.write(jpeg)
        try:
            answer = describe_image(_make_llm(config, quiet=True), jpeg, args.question)
        except LLMError as exc:
            print(f"LLM エラー: {exc}", file=sys.stderr)
            return 1
        return _print(args, {"answer": answer, "bytes": len(jpeg)}, answer)
    raise AssertionError(args.command)


def _make_llm(config: Config, quiet: bool = False) -> LLMClient | None:
    llm_cfg = config.llm
    if llm_cfg.provider == "rules":
        if not quiet:
            print("llm.provider が rules です。設定ファイルで openai か anthropic を指定してください。", file=sys.stderr)
        return None
    try:
        return LLMClient(llm_cfg)
    except LLMError as exc:
        if not quiet:
            print(str(exc), file=sys.stderr)
        return None


def _install_sigint(controller) -> None:
    def handler(_signum, _frame):
        controller.emergency_stop("SIGINT")
        print("\n緊急停止しました（Ctrl+C）。", file=sys.stderr)
        raise SystemExit(130)

    try:
        signal.signal(signal.SIGINT, handler)
    except ValueError:  # not in main thread (e.g. tests)
        pass


def _ask(prompt: str) -> bool:
    if not sys.stdin.isatty():
        print(f"{prompt}\n確認が必要です。--yes を付けて再実行してください。", file=sys.stderr)
        return False
    answer = input(f"{prompt} [はい/いいえ] ").strip().lower()
    return answer in ("はい", "y", "yes")


def _format_result(result) -> str:
    extra = ""
    if result.data.get("missing"):
        extra = "\n未完了: " + ", ".join(result.data["missing"])  # type: ignore[arg-type]
    if result.data.get("clamped"):
        extra += "\n制限値で丸めた項目: " + ", ".join(result.data["clamped"])  # type: ignore[arg-type]
    return f"[{result.status}] {result.message}{extra}"


def _format_config(config: Config) -> str:
    r, s, llm = config.robot, config.safety, config.llm
    return (f"robot: {r.model} backend={r.backend} iface={r.network_interface} domain={r.domain_id}\n"
            f"safety: read_only={s.read_only} confirm={s.require_confirmation} "
            f"vx<={s.max_linear_speed} vy<={s.max_lateral_speed} vyaw<={s.max_yaw_speed} t<={s.max_move_seconds}s\n"
            f"llm: {llm.provider} {llm.resolved_model() if llm.provider != 'rules' else ''}\n"
            f"source: {config.source_path or '(built-in defaults)'}")


def _print(args, data: object, text: str, ok: bool = True) -> int:
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        print(text)
    return 0 if ok else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
