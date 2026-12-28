# 世界史 次元の旅

An interactive world history app that zooms out from a single person to all of history (Japanese / English)

世界史を「点・線・面・俯瞰」の4つの見方で行き来する、ブラウザで動く学習アプリです。
ひとりの人物から始めて、その国の歴史、同じ年の世界、世界史全体へと視野を広げられます。

![6つの年の世界地図を並べて見比べる画面](docs/overview.png)

## 主な機能

| 見方 | 見えるもの |
|---|---|
| 0 点 | ひとりの人物、ひとつの出来事やしくみ。前後のつながりと、同じころの世界 |
| 1 線 | ひとつの国や文明の、始まりから終わりまで |
| 2 面 | ある年の世界。地図と、地域ごとの様子 |
| 3 俯瞰 | 世界史全体の年表。6つの年の地図を並べて見比べることもできる |
| 旅 | テーマごとに、人物や出来事を順番に読む（12本、1本5分ほど） |

- 人物・出来事・しくみ 770件、国と文明 121、出来事どうしのつながり 144本
- 4択のクイズ
- 名前での検索
- 日本語と英語の切り替え
- パソコンとスマートフォンに対応

![1年の世界を地図で見る画面](docs/plane.png)

## 動かし方

Python 3 があれば、追加のインストールは要りません。文字と地図の部品を読み込むため、インターネット接続が必要です。

```
git clone https://github.com/taisei-lab/history_travel.git
cd history_travel
python -m http.server 8000
```

ブラウザで http://localhost:8000/ を開いてください。`index.html` を直接開くと、データを読み込めないため動きません。

## 内容について

- 個人が、世界史の学び直しのために作っています。文章とプログラムは、AI（Claude）を使って作りました。
- 年代には諸説があり、まちがいがあるかもしれません。大事なことは、ほかの資料でも確かめてください。
- 学習用に選んだ項目なので、取り上げ方にかたよりがあるかもしれません。
- 今も動いている出来事は、2026年12月の時点で書いています。

まちがいを見つけたら、[Issues](https://github.com/taisei-lab/history_travel/issues) で教えてください。

## ファイルの構成

| ファイル | 内容 |
|---|---|
| `index.html` | アプリ本体（画面とプログラム） |
| `data.json` | 文明・項目・つながり・旅のデータ |
| `images/` | 項目の画像 |
| `maps/` | 世界地図のデータ |
| `tools/` | データの検査や追加に使う Python スクリプト |

項目の足し方や直し方は [tools/README.md](tools/README.md) にあります。データを直したら、次のコマンドで検査できます。

```
python tools/check_data.py
```

## ライセンス

| 対象 | 利用条件 |
|---|---|
| プログラム | [MIT License](LICENSE) |
| 文章とデータ（`data.json` など。画像と地図を除く） | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)（作者名は taisei-lab と書いてください） |
| 画像（`images/`、`docs/` の画面に写っているものも含む） | それぞれの元の利用条件。作者・ライセンス・元のページは `data.json` の `img` にあり、アプリの画面にも表示されます。大きさを縮小しています |
| 地図（`maps/`） | [Natural Earth](https://www.naturalearthdata.com/)（パブリックドメイン）。[world-atlas](https://github.com/topojson/world-atlas) で配布されているファイルを使用 |
