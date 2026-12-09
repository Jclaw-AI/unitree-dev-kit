<p align="center">
  <img src="docs/brand/hero.png" alt="unitree-dev-kit — Unitree Go2 / R1 を Python から安全に動かすための非公式開発キット。実機なしのモック・シミュレーション、速度制限と緊急停止、LLM エージェント制御に対応" width="100%">
</p>

<p align="center"><b>Unitree Go2 / R1 を Python から安全に動かすための非公式開発キット。実機なしのモック・シミュレーション、速度制限と緊急停止、LLM エージェント制御に対応</b></p>

<p align="center">
  <a href="https://github.com/Jclaw-AI/unitree-dev-kit/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Jclaw-AI/unitree-dev-kit/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=0A0D14&color=00D2FF"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-Apache_2.0-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit"><img alt="Powered by APIRouter" src="https://img.shields.io/badge/Powered_by-APIRouter-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://jclawai.net"><img alt="JClawAI" src="https://img.shields.io/badge/JClawAI-open_source-00D2FF?style=for-the-badge&labelColor=0A0D14"></a>
</p>

<p align="center"><b>日本語</b> · <a href="README.en.md">English</a> · <a href="#クイックスタート">クイックスタート</a> · <a href="https://jclawai.net">jclawai.net</a></p>


> [!IMPORTANT]
> **非公式プロジェクトです。** Unitree Robotics とは関係がなく、承認・支援も受けていません。
> 「Unitree」「Go2」「R1」は各社の商標です。ロボットを動かす前に必ず [安全ガイド](docs/safety.md) を読んでください。

## 特長

- **Go2（四足）と R1（人型）を同じ書き方で。** `udk do stand_up`、`udk say "前に進んで"`、Python からは `controller.request("move", {...})`。機種ごとのコードは `go2/` と `r1/` に分かれています。
- **ロボットがなくても動きます。** `mock` バックエンドが姿勢・位置・バッテリーなどを再現し、テストは CI（GitHub ホストのランナー）だけで通ります。公式シミュレーター unitree_mujoco への接続（`sim`）にも対応しています。
- **安全レイヤーを必ず通ります。** 実機は既定で読み取り専用、動作には人の確認、速度と時間は上限で丸め、移動の最後には必ず停止指令、Ctrl+C で非常停止、「止まれ」は最優先。
- **日本語の指示と LLM エージェント。** オフラインのルールベース日本語解析に加え、OpenAI / Anthropic 互換 API の LLM が「提案」したアクションを安全レイヤー経由で実行します。LLM は確認を代行できません。
- **公式 SDK は同梱しません。** BSD-3-Clause の [unitree_sdk2_python](https://github.com/unitreerobotics/unitree_sdk2_python) を利用者がインストールして使います。本体は Python 標準ライブラリだけで動きます。

## 技術的なポイント

- **ポリシーとドライバーを分離しています。** ドライバー（mock / sdk）は「確実に止まる」「時間を区切る」だけを守り、許可・確認・上限は `SafeController` が一か所で判断します。LLM・CLI・Python API のどこから来ても同じ判定を通ります。
- **移動は「秒数つき」しか受け付けません。** Go2 の `SportClient.Move` は速度指令なので、一定間隔で送り直し、終了・中断・例外のどれでも `finally` で `StopMove` を送ります。R1 は `SetVelocity` の duration をロボット側にも渡したうえで、最後に速度 0 を送ります。
- **停止語は LLM より先に判定します。** 通信待ちなしで止まり、「立たないで」のような否定つきの指示も停止として扱います。動作語は完全一致だけなので、雑談で動き出しません。
- **危険な値は設定ファイルの段階で拒否します。** 1.0 m/s・1.5 rad/s・10 秒を超える上限は読み込み時にエラーになります。R1 の実機は、非常停止の確認や人数などのチェックリストがそろうまで動きません。
- **IP やインターフェース名はコードに書きません。** すべて `config/*.toml` と環境変数で指定し、ローカル設定は `.gitignore` 済みです。

## 仕組み

```
CLI / Python / 日本語ルール / LLM
              │  提案: action + params
              ▼
        SafeController ── 停止語・e-stop ・read_only・チェックリスト・確認・速度/時間の丸め
              │
     ┌────────┼─────────┐
     ▼        ▼         ▼
   mock      sim       sdk
 (メモリ)  (unitree_   (unitree_sdk2py
           mujoco)     → 実機 Go2 / R1)
```

## クイックスタート

```bash
git clone https://github.com/Jclaw-AI/unitree-dev-kit.git
cd unitree-dev-kit
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

udk doctor                         # 環境チェック（mock なら SDK 不要）
udk actions                        # 使えるアクションと日本語の言い方
udk chat                           # mock の Go2 と対話。「立って」→「はい」→「前に進んで」
udk chat --robot r1                # R1 も同じように
python -m pytest -q                # テスト（ロボット不要）
```

LLM で動かす場合は `.env.example` を参考に API キーを設定し、`config/robot.local.toml` の `[llm]` で接続先を選びます（[docs/llm-agent.md](docs/llm-agent.md)）。

```bash
cp .env.example .env               # API キーを設定
cp config/robot.example.toml config/robot.local.toml
udk chat --llm -c config/robot.local.toml
```

### 実機で使う

```bash
pip install -e ".[sdk]"
scripts/bootstrap_unitree_sdk.sh   # 公式 SDK を third_party/ に取得してインストール
udk doctor -c config/robot.local.toml --backend sdk
udk state  -c config/robot.local.toml --backend sdk    # まず読み取りだけ
```

`read_only = false` にする前に [安全ガイド](docs/safety.md) のチェックリストを確認してください。SDK の準備は [docs/sdk-setup.md](docs/sdk-setup.md)、ロボットなしでの確認は [docs/simulation.md](docs/simulation.md)、R1 固有の注意は [docs/r1.md](docs/r1.md) にあります。

## コマンド

| コマンド | 内容 |
|---|---|
| `udk doctor` | Python・公式 SDK・NIC・安全設定・API 設定を確認 |
| `udk config` | 有効な設定を表示 |
| `udk actions` | アクション一覧と言い方の例 |
| `udk state` | 状態の読み取り（書き込みなし） |
| `udk do <action> [--vx ..] [--seconds ..] [--yes]` | アクションを 1 つ実行 |
| `udk say "<日本語 / English>" [--llm] [--yes]` | 自然文で 1 回指示 |
| `udk chat [--llm]` | 対話モード（「止まれ」・Ctrl+C で停止） |
| `udk look "<質問>" [--save x.jpg]` | Go2 のカメラ画像について LLM に質問 |
| `udk stop` | すぐに停止指令を送る |

共通オプション: `-c <config>`、`--robot go2|r1`、`--backend mock|sim|sdk`、`--iface <NIC>`、`--json`

## API の設定

LLM を使う機能（`--llm`、`udk look`）だけが API を使います。ルールベースの日本語解析はオフラインで動きます。
OpenAI 互換 API と Anthropic 互換 API のどちらでも動きます。`.env` で接続先を切り替えてください。

| 変数 | 説明 |
|---|---|
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` | OpenAI 互換 API の接続先とキー |
| `ANTHROPIC_BASE_URL` / `ANTHROPIC_API_KEY` | Anthropic 互換 API の接続先とキー |

おすすめは [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit) です。1 つのキーで主要なモデルをまとめて使えます。もちろん各社の公式 API や、ほかの互換サービスもそのまま使えます。

## 安全について

このソフトウェアは「現状のまま」提供され、ロボットの動作によるけが・物損について作者は責任を負いません（[LICENSE](LICENSE)）。ソフトウェアの停止機能はハードウェアの非常停止の代わりになりません。実機では必ず非常停止を手の届く位置に置き、周囲に人がいない場所で、低速から試してください。

## コントリビュート

Issue や Pull Request を歓迎します。[CONTRIBUTING.md](CONTRIBUTING.md) をご覧ください。
質問や雑談は [JClawAI コミュニティ](https://jclawai.net) へどうぞ。

## ライセンス

[Apache-2.0](LICENSE)

---

<a href="https://jclawai.net">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logotype-dark-bg.svg">
    <img alt="JClawAI" src="docs/brand/logotype.svg" width="140">
  </picture>
</a>

日本の AI ビルダーのための、オープンソースとコミュニティ。 Powered by [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit).
