<p align="center">
  <img src="docs/brand/hero.png" alt="unitree-dev-kit — Unofficial dev kit for safely driving Unitree Go2 / R1 from Python: mock & simulation backends, speed limits and e-stop, LLM agent control" width="100%">
</p>

<p align="center"><b>Unofficial dev kit for safely driving Unitree Go2 / R1 from Python: mock & simulation backends, speed limits and e-stop, LLM agent control</b></p>

<p align="center">
  <a href="https://github.com/Jclaw-AI/unitree-dev-kit/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Jclaw-AI/unitree-dev-kit/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=0A0D14&color=00D2FF"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-Apache_2.0-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit"><img alt="Powered by APIRouter" src="https://img.shields.io/badge/Powered_by-APIRouter-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://jclawai.net"><img alt="JClawAI" src="https://img.shields.io/badge/JClawAI-open_source-00D2FF?style=for-the-badge&labelColor=0A0D14"></a>
</p>

<p align="center"><a href="README.md">日本語</a> · <b>English</b> · <a href="#quick-start">Quick start</a> · <a href="https://jclawai.net">jclawai.net</a></p>


> [!IMPORTANT]
> **This is an unofficial project.** It is not affiliated with, endorsed by, or sponsored by Unitree Robotics.
> "Unitree", "Go2" and "R1" are trademarks of their respective owners. Read the [safety guide](docs/safety.md) before moving a robot.

## Features

- **Go2 (quadruped) and R1 (humanoid) with one interface.** `udk do stand_up`, `udk say "go forward"`, or `controller.request("move", {...})` from Python. Model-specific code lives in `go2/` and `r1/`.
- **Runs without a robot.** The `mock` backend models posture, odometry, battery and settings, so the whole test suite passes on GitHub-hosted CI. A `sim` backend connects to the official unitree_mujoco simulator.
- **Everything goes through a safety layer.** Read-only by default on hardware, human confirmation for motion, clamped speeds and bounded durations, a stop command at the end of every move, Ctrl+C e-stop, and stop phrases always win.
- **Japanese commands and an LLM agent.** An offline rule-based Japanese/English parser, plus an LLM (any OpenAI- or Anthropic-compatible API) that *proposes* actions which then pass through the safety layer. The LLM cannot confirm on your behalf.
- **The official SDK is not bundled.** You install the BSD-3-Clause [unitree_sdk2_python](https://github.com/unitreerobotics/unitree_sdk2_python) yourself. The kit itself only needs the Python standard library.

## How it works

```
CLI / Python / Japanese rules / LLM
              │  proposal: action + params
              ▼
        SafeController ── stop phrases, e-stop, read_only, checklist, confirmation, clamping
              │
     ┌────────┼─────────┐
     ▼        ▼         ▼
   mock      sim       sdk
 (memory)  (unitree_   (unitree_sdk2py
           mujoco)     → real Go2 / R1)
```

## Quick start

```bash
git clone https://github.com/Jclaw-AI/unitree-dev-kit.git
cd unitree-dev-kit
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

udk doctor                         # environment check (no SDK needed for mock)
udk actions                        # actions and example phrases
udk chat                           # talk to a mock Go2: "stand up" -> "yes" -> "go forward"
udk chat --robot r1                # same for R1
python -m pytest -q                # tests, no robot needed
```

For LLM control, set an API key (see `.env.example`) and pick the endpoint in `[llm]` of your config ([docs/llm-agent.md](docs/llm-agent.md), Japanese).

```bash
cp .env.example .env
cp config/robot.example.toml config/robot.local.toml
udk chat --llm -c config/robot.local.toml
```

### On a real robot

```bash
pip install -e ".[sdk]"
scripts/bootstrap_unitree_sdk.sh   # fetch the official SDK into third_party/ and install it
udk doctor -c config/robot.local.toml --backend sdk
udk state  -c config/robot.local.toml --backend sdk    # read-only first
```

Go through the checklist in the [safety guide](docs/safety.md) before setting `read_only = false`.
More: [SDK setup](docs/sdk-setup.md), [running without a robot](docs/simulation.md), [R1 notes](docs/r1.md).

## Commands

| Command | What it does |
|---|---|
| `udk doctor` | Check Python, official SDK, NIC, safety and API settings |
| `udk config` | Show the effective config |
| `udk actions` | List actions and example phrases |
| `udk state` | Read robot state (no writes) |
| `udk do <action> [--vx ..] [--seconds ..] [--yes]` | Run one action |
| `udk say "<text>" [--llm] [--yes]` | One natural-language command |
| `udk chat [--llm]` | Interactive session (say "stop" or press Ctrl+C) |
| `udk look "<question>" [--save x.jpg]` | Ask an LLM about the Go2 camera image |
| `udk stop` | Send a stop command now |

Common options: `-c <config>`, `--robot go2|r1`, `--backend mock|sim|sdk`, `--iface <NIC>`, `--json`

## API configuration

Only LLM features (`--llm`, `udk look`) call an API; the rule-based parser works offline.
Works with any OpenAI-compatible or Anthropic-compatible API. Choose the endpoint in `.env`.

| Variable | Description |
|---|---|
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` | Endpoint and key for an OpenAI-compatible API |
| `ANTHROPIC_BASE_URL` / `ANTHROPIC_API_KEY` | Endpoint and key for an Anthropic-compatible API |

We recommend [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit): one key for all major models. Official provider APIs and other compatible services work just as well.

## Safety

This software is provided "as is", without warranty; the authors are not liable for injury or damage caused by robot motion ([LICENSE](LICENSE)). Software stop is not a substitute for a hardware emergency stop. On a real robot, keep the e-stop within reach, clear the area, and start slow.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).
For questions and discussion, join the [JClawAI community](https://jclawai.net).

## License

[Apache-2.0](LICENSE)

---

<a href="https://jclawai.net">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logotype-dark-bg.svg">
    <img alt="JClawAI" src="docs/brand/logotype.svg" width="140">
  </picture>
</a>

Open source and community for AI builders in Japan. Powered by [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit).
