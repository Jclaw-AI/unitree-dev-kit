# ロボットなしで動かす / Running without a robot

## mock バックエンド（既定）

`backend = "mock"` はメモリ上の簡易モデルです。外部依存なしで、CI でも動きます。

- Go2: 姿勢（伏せ / 立ち）、位置と向き（速度 × 時間で積分）、バッテリー、音量、明るさ、障害物回避
- R1: FSM（横 / 立ち / ダンプ）、歩行モード、位置と向き
- 実機と同じ前提条件を再現します（例: 立っていないと移動できない、R1 は歩行モードでないと移動できない）
- カメラは 1×1 ピクセルのダミー JPEG を返します

1 回の `udk` 実行ごとに状態は初期化されます。続けて試すときは `udk chat` を使ってください。

```bash
udk chat --robot go2
> 立って
「立ち上がる」を実行します。よろしいですか？（はい / いいえ）
> はい
立ち上がりました
> 前に進んで
> はい
移動しました
> 今の状態は
```

## sim バックエンド（unitree_mujoco）

`backend = "sim"` は公式 SDK をループバック（`lo`、DDS ドメイン 1）で
[unitree_mujoco](https://github.com/unitreerobotics/unitree_mujoco) に接続します。

```bash
scripts/bootstrap_unitree_sdk.sh --with-mujoco
# unitree_mujoco の README に従ってシミュレーターをビルド・起動（robot: go2 または r1）
udk state --backend sim --robot go2
```

注意:

- unitree_mujoco が提供するのは主に**低レベル**の状態（`rt/lowstate` など）とモーター指令です。
  `SportClient`（Go2）や `LocoClient`（R1）の高レベル API はシミュレーター側にサービスがないため、
  `sim` では**状態の読み取りと DDS 配線の確認**が中心になります
- R1 のモデルは unitree_mujoco に含まれていますが、上流 README の対応ロボット一覧にはまだ明記されていません
- シミュレーションの結果は、実機の動作・非常停止・転倒時の挙動を保証しません
