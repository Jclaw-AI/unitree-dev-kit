# LLM でロボットを動かす / LLM control

`udk say --llm` / `udk chat --llm` は、自然文を LLM に渡して**アクションの提案**を受け取り、
それを安全レイヤー（[safety.md](safety.md)）に通します。

```
ユーザー ─▶ 停止語のローカル判定 ─▶ LLM（提案: {"reply", "action", "params"}）
                │                          │
                ▼                          ▼
            即停止                 カタログ照合 → 確認（人の「はい」）→ 速度・時間の丸め → ロボット
```

- LLM が返せるのはカタログにあるアクション ID だけです。未知の ID は実行しません
- 速度・秒数は LLM が何を返しても設定の上限で丸めます
- 確認の「はい」はユーザーの入力からローカルで判定します。LLM の出力では確認できません
- 停止語は LLM を呼ぶ前に判定します（通信待ちなし）
- 一度に 1 アクションだけ。連続実行はしません

## 接続先の設定

OpenAI 互換と Anthropic 互換のどちらでも動きます。既定の接続先は
[APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=unitree-dev-kit) です。

```toml
# config/robot.local.toml
[llm]
provider = "openai"        # または "anthropic"
model = "gpt-4.1-mini"     # 接続先で使えるモデル名
```

```bash
export OPENAI_API_KEY=...                       # .env.example を参照
export OPENAI_BASE_URL=https://apirouter.jp/v1  # 省略時の既定値。OpenAI 公式やローカル LLM に変更可
udk chat --llm -c config/robot.local.toml
```

| 変数 | 既定値 |
|---|---|
| `OPENAI_BASE_URL` | `https://apirouter.jp/v1` |
| `ANTHROPIC_BASE_URL` | `https://apirouter.jp` |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | なし（必須） |
| `UDK_LLM_PROVIDER` / `UDK_LLM_MODEL` / `UDK_LLM_BASE_URL` | 設定ファイルを上書き |

ローカル LLM（Ollama、vLLM、LM Studio など）の OpenAI 互換エンドポイントもそのまま使えます。

## カメラ + 画像の質問（Go2）

```bash
udk look "前に何がありますか？" --llm -c config/robot.local.toml --save frame.jpg
```

`VideoClient.GetImageSample()` で 1 枚取得し、画像入力に対応したモデルに質問します。
`provider = "rules"` のときは画像のサイズだけを返します。

## 音声について

このキットはテキスト入力までを扱います。音声認識・音声合成は、好きな ASR / TTS の出力を
`Agent.handle(text)` に渡す形で組み込んでください（[examples/python_api.py](../examples/python_api.py)）。
