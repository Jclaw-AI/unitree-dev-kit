# コントリビューションガイド / Contributing

unitree-dev-kit への貢献を歓迎します。

## 進め方

1. 大きな変更の前に Issue で相談してください（小さな修正はそのまま PR で OK です）
2. リポジトリを fork して、トピックブランチで作業してください
3. Pull Request を作成し、テンプレートに沿って変更内容を書いてください
4. CI が通ること、レビューで承認されることがマージの条件です

## お願い

- API キー、個人情報、社内情報をコミットしないでください。`.env` は `.gitignore` 済みです
- 新しい依存ライブラリを追加する場合は、ライセンスを PR に書いてください
- Issue・PR は日本語でも英語でも大丈夫です
- 安全レイヤー（`safety.py`、各ドライバーの停止処理）を変える PR には、必ずテストを付けてください
- 宙返り・ジャンプ・全関節脱力など危険度の高い API をカタログに追加する場合は、先に Issue で相談してください
- 実機で確認した内容は、機種・SDK のバージョン・条件を PR に書いてください（IP アドレスやシリアル番号は書かないでください）
- Unitree 公式 SDK のソースコードはコミットしないでください（`third_party/` は `.gitignore` 済みです）

## ライセンス

コントリビュートされたコードは、このリポジトリの [LICENSE](LICENSE) で公開されることに同意したものとみなします。

---

## How to contribute

1. Open an issue before large changes (small fixes can go straight to a PR)
2. Fork the repository and work on a topic branch
3. Open a pull request and fill in the template
4. CI must pass and a maintainer must approve before merge

Never commit API keys, personal data, or private information. Issues and PRs are welcome in Japanese or English.
Changes to the safety layer must come with tests. Discuss high-risk robot APIs (flips, jumps, zero torque) in an issue first.
Do not commit Unitree SDK sources; `third_party/` is gitignored. When you report results on real hardware, include the model and SDK version, but never IP addresses or serial numbers.
By contributing, you agree that your contributions are licensed under the repository's [LICENSE](LICENSE).
