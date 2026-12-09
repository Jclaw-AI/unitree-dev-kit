# 安全ガイド / Safety guide

> **このキットのソフトウェア安全機能は、ハードウェアの非常停止の代わりにはなりません。**
> Software safety in this kit does **not** replace a hardware emergency stop.

実機（`backend = "sdk"`）を動かす前に、必ずこのページを最後まで読んでください。
ロボットは重く、速く、転倒します。けが・物損の責任は運用者にあります（[LICENSE](../LICENSE) の免責を参照）。

## 1. 実機を動かす前のチェックリスト

| 項目 | Go2（四足） | R1（人型） |
|---|---|---|
| 人数 | 2 名以上を推奨 | **2 名以上必須**（1 名は非常停止専任） |
| 非常停止 | リモコンの停止操作を手元に。位置と効果を事前に確認 | **外付けハードウェア非常停止**の配線・効果を事前に確認 |
| 場所 | 周囲 3 m 以上を空ける。段差・ガラス・ケーブルを除く | 同左。吊り下げ（ガントリー / ハーネス）または転倒しても安全な支えを用意 |
| 姿勢 | 伏せた状態から開始 | 仰向け / 吊り下げ状態から開始 |
| バッテリー | 残量・外観・発熱を確認 | 同左 |
| 開発モード | 公式手順でネットワーク・開発モードを準備 | 公式手順で debug mode を確認 |

R1 の `L2+B`（ソフトウェアのダンピング）は非常停止ではありません。ダンピングに入ると、支えのない人型ロボットは倒れます。
R1 上部の `Stand up / Lie down` ボタンも非常停止ではありません。

## 2. キットが行うこと

すべての指令（CLI、ルールベースの日本語解析、LLM）は `SafeController` を通ります。

| 仕組み | 内容 |
|---|---|
| `read_only`（既定 `true`） | 実機では、動作・設定変更をすべて拒否。読み取りと停止だけ許可 |
| 確認（既定 `true`） | 動作の前に人の「はい」/ `--yes` が必要。**LLM は確認を代行できません** |
| 速度・時間の上限 | `max_linear_speed` / `max_lateral_speed` / `max_yaw_speed` / `max_move_seconds` で丸める。コード側にも上限（1.0 m/s、1.5 rad/s、10 s）があり、それを超える設定は読み込み時にエラー |
| 時間を区切った移動 | 移動は必ず秒数つき。終了時・中断時・例外時に必ず停止指令（Go2: `StopMove`、R1: 速度 0）を送る |
| 停止の最優先 | 「止まれ」「ストップ」「やめて」「stop」などはどの経路でも最優先。LLM を呼ぶ前にローカルで判定 |
| 否定は停止扱い | 「立たないで」「don't go forward」のような否定つきの動作語は停止として扱う |
| 完全一致 | 動作語は完全一致のみ。「前に進んでいる気がする」で動き出さない |
| ソフト非常停止 | Ctrl+C でラッチ式の非常停止（停止指令 + 以降の動作を拒否） |
| チェックリスト | R1 の実機では `[safety.checklist]` がすべて満たされるまで動作を拒否（Go2 は `require_checklist = true` で有効） |
| 公開しない API | R1 の `ZeroTorque`、Go2 の宙返り・ジャンプ系など危険度の高い API はカタログに入れていない |

## 3. 推奨する進め方

1. `backend = "mock"` で一通り試す（ロボット不要）
2. `udk doctor --backend sdk` で SDK・ネットワークを確認
3. `read_only = true` のまま `udk state` / `udk do query_battery` で読み取りだけ確認
4. チェックリストを埋め、`read_only = false` にして、**低速・短時間**の動作から 1 つずつ確認
5. LLM 制御は、上記がすべて問題ない状態になってから

## 4. 既知の限界

- ソフトウェア停止は、ネットワーク断・プロセス停止・SDK の不具合では効きません
- `udk stop` は別プロセスから停止指令を送りますが、DDS 通信が生きている必要があります
- チェックリストは運用者の自己申告です。ソフトウェアは現場を確認できません

---

**English summary.** Every command passes through `SafeController`: read-only by default on real hardware,
human confirmation for motion (an LLM cannot confirm), clamped velocities and bounded durations with an
explicit stop at the end, stop phrases handled locally before any LLM call, negated commands treated as
stop, Ctrl+C latches a software e-stop, and R1 motion on hardware is refused until the operator checklist
is complete. None of this replaces a hardware e-stop. Start in `mock`, then read-only on the robot, then
slow single motions, and only then LLM control.
