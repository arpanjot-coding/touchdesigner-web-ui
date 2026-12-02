# TouchDesigner Web UI

[英語・その他の言語](../../README.md)

TouchDesigner でキオスク端末、インスタレーション、インタラクティブな画面向けの HTML インターフェースを作成できます。HTML、CSS、JSON でページを作成すると、ブートストラップ拡張がネットワークを構築します。Web Render TOP がページを表示し、ローカルの WebSocket がボタン操作やパラメーターの変更を伝えます。

## クイックスタート

1. リポジトリをクローンまたはダウンロードし、フォルダー構成を保ってください。
2. TouchDesigner で [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe) を開き、ブートストラップ COMP を探します。既存のプロジェクトに追加する場合は[セットアップガイド](../../SETUP_GUIDE.md)を参照してください。
3. **Settings → Project Path** に `core/`、`pages/`、`td_python/` が入っているリポジトリのフォルダーを指定します。パスの区切りには `/` を使います。
4. **Build** を押して、`transitions_out` で出力映像を確認します。ボタンを試すには、画面を含む Container COMP の **Viewer Active** をオンにして、そのビューアー内をクリックします。

[操作ガイド（英語）](../OPERATING_GUIDE.md) · [ダッシュボードのチュートリアル（英語）](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

サンプルは `start_page`、`page_one`、`end_page` の順に進みます。連携には Web Render TOP と Web Server DAT が使える TouchDesigner が必要です。付属の設定で API キーは不要です。

## プロジェクトのカスタマイズ

レイアウトは `pages/<name>/index.html` と対応する CSS、テキスト・位置・翻訳は `content.json`、テーマや共有設定は `core/master.json` で変更します。HTML の `data-td-id` は `content.json` のキーと一致させてください。再利用可能なコンポーネントは `core/components/` に、拡張は `td_python/` にあります。

ページを追加するには、`index.html` と `content.json` を含むフォルダーを作り、**Rebuild** を押します。**Rebuild** は生成済みのオペレーターを置き換えるため、事前にプロジェクトを保存し、独自の作業は生成対象の外に置いてください。ナビゲーション、エフェクト、翻訳、分析については[開発者ガイド](../../DEVELOPER_GUIDE.md)を参照してください。

## ブラウザーでのプレビュー

Python 3 をインストールしたら、リポジトリのルートで次のコマンドを実行します。

```sh
python -m http.server 8000 --bind 127.0.0.1
```

`http://127.0.0.1:8000/pages/start_page/` を開いて HTML と JSON を確認します。ナビゲーション、画面遷移、パラメーター同期、CSV 分析は TouchDesigner でテストしてください。WebSocket は同じコンピューター内での利用を想定しています。

## フィードバックとライセンス

[GitHub で issue を作成](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues)し、TouchDesigner のビルド、OS、再現手順を記載してください。

同梱フォントの [Inter](../../assets/fonts/Inter-OFL.txt) と [Orbitron](../../assets/fonts/Orbitron-OFL.txt) は SIL Open Font License 1.1 で配布されています。プロジェクトのコードには現在、全体に適用されるライセンスがありません。
