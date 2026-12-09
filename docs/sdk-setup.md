# 公式 SDK のセットアップ / Official SDK setup

このキットは Unitree 公式 SDK を**同梱しません**。`backend = "sdk"` / `"sim"` を使うときだけ、
利用者が公式リポジトリから取得してインストールします。

| リポジトリ | ライセンス | 用途 |
|---|---|---|
| [unitree_sdk2_python](https://github.com/unitreerobotics/unitree_sdk2_python) | BSD-3-Clause | `unitree_sdk2py`（このキットが import する Python SDK） |
| [unitree_sdk2](https://github.com/unitreerobotics/unitree_sdk2) | BSD-3-Clause | C++ SDK（参考・C++ ツール用） |
| [unitree_mujoco](https://github.com/unitreerobotics/unitree_mujoco) | BSD-3-Clause | MuJoCo シミュレーター（`sim` バックエンド） |

## 手順

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[sdk]"                      # cyclonedds==0.10.2, numpy, opencv-python
scripts/bootstrap_unitree_sdk.sh             # third_party/ に clone して unitree_sdk2py を pip install -e
udk doctor --backend sdk --iface enp3s0      # 有線 NIC 名は環境に合わせて
```

CycloneDDS のビルドで失敗する場合は、[unitree_sdk2_python の README](https://github.com/unitreerobotics/unitree_sdk2_python)
にある `CYCLONEDDS_HOME` の手順に従ってください。

## ネットワーク

- ロボットとは**有線**で接続し、公式ドキュメントに従って開発 PC 側の NIC に固定 IP を設定します
- IP アドレス・NIC 名・DDS ドメインはコードに書かず、`config/robot.local.toml` か環境変数
  （`UDK_NETWORK_INTERFACE`、`UDK_DOMAIN_ID`）で指定します
- `config/robot.local.toml` と `third_party/` は `.gitignore` 済みです

## 動作確認済み・未確認

- Go2: `SportClient` / `VuiClient` / `ObstaclesAvoidClient` / `RobotStateClient` / `VideoClient` の公開 API に対応
- R1: `unitree_sdk2py.r1.loco.r1_loco_client.LocoClient` の公開 API（FSM、速度、腕タスク）に対応
- 公式 SDK の API は更新されることがあります。実機で使う前に、手元の SDK のバージョンで
  `tests/` のフェイクと実際のメソッド名が一致しているか確認してください
