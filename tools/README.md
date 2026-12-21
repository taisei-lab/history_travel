# data.json 用ツール

世界史のデータ（`data.json`）をチェックしたり、項目を追加したりする Python スクリプトです。
標準ライブラリだけで動きます。プロジェクトのフォルダ（`history_travel`）で実行してください。

## チェックする

```
python tools/check_data.py
```

文明IDの打ち間違い、同じ文明内での名前の重複、生年と没年の逆転、0年などを「エラー」、
文明の期間外の出来事や、英語表示用の欄（`name_en` など）がない項目などを「注意」として表示します。エラーがあると終了コード 1 になります。

`--fix` を付けると、項目を年順に並べ替えて書式を整えて保存します（エラーがあるときは保存しません）。

## CSV から追加する

1. `tools/sample_items.csv` をコピーして、追加したい項目を1行1件で書く
2. まず `--dry-run` で確かめる（保存しない）

   ```
   python tools/add_items.py 追加分.csv --dry-run
   ```

3. 問題がなければ `--dry-run` を外して実行する。年順の位置に自動で入ります

| 列 | 書き方 |
|---|---|
| type | `event`（出来事）か `person`（人物） |
| civ | 文明ID（`data.json` の `civs` の `id`。例: `rome`, `han`, `japan`） |
| year | 年。紀元前はマイナス（前44年 → `-44`）。人物は生年 |
| year2 | 人物の没年（出来事は空） |
| name | 名前（同じ文明の中で重複しないこと） |
| approx | `year` が推定（「頃」を付ける）なら `1` |
| approx2 | `year2` が推定なら `1` |
| place, lat, lon | （任意）都と違う場所の地名と緯度・経度（例: `関ヶ原`, `35.37`, `136.47`）。空なら地図ではその年の文明の都に出る |
| desc | 説明文 |
| name_en, desc_en, place_en | （任意）英語表示用の名前・説明・地名。空なら英語表示でも日本語のまま出ます |

文明の都は `data.json` の各文明の `capitals` に、`{"from": 年, "name": 都, "name_en": 英語名, "lat": 緯度, "lon": 経度}` の形で年順に書きます（都が移ったら1件ずつ足す）。

## 英語表示用の欄

アプリの右上のボタンで英語表示に切り替えられます。英語の文字は `data.json` の次の欄から出します（ない場合は日本語のまま表示）。

- 地域・文明・都：`name_en`
- 文明の時代 `eras`：`[始まり, 終わり, "日本語名", "英語名"]` の4つ目
- 出来事・人物：`name_en`、`desc_en`、場所がある項目は `place_en`

エラーが1つでもあると何も保存しないので、安心して試せます。
Excel で編集した場合は「CSV UTF-8」で保存するのがおすすめです（Shift-JIS の CSV も読めます）。

## 出来事のつながり

`data.json` の最後の `links` に、1行1件で書きます。0次元のカードの「つながり」欄に、「この前」「この後」として出ます。

```
{"from": "japan:ペリー来航", "to": "japan:明治維新", "type": "cause",
 "note": "日本語の説明（1文）", "note_en": "English note",
 "src": [{"title": "記事名", "url": "https://…"}]}
```

| 欄 | 書き方 |
|---|---|
| from, to | つなぐ2つの項目。`文明ID:名前`（名前は `items` の `name` そのまま） |
| type | `cause`（きっかけ）、`influence`（影響）、`related`（関わり）のどれか |
| note, note_en | どうつながるかの短い説明。諸説あるものは入れない |
| src | 出典。記事名と `https://` で始まる URL。1件以上 |

項目の名前を変えると、その項目を指すつながりが切れます。`check_data.py` がエラーで知らせるので、`from` / `to` も直してください。
出典がないつながりは「注意」になり、画面では「出典未確認」と表示されます。

## 画像

0次元のカードに出す画像は `images/` に置き、`data.json` の項目の `img` に書きます。次のツールが Wikimedia Commons から集めて、両方を自動で書き込みます。

```
python tools/fetch_images.py --dry-run            # 調べるだけ
python tools/fetch_images.py                      # 画像のない人物すべて（--type event で出来事）
python tools/fetch_images.py --redo "japan:空海"   # 指定した項目だけ取り直す
```

- 英語版 Wikipedia の `name_en` と同じ名前の記事から、代表画像を取ります。集めたあとは、別人や地図になっていないかを目で確かめてください。
- 記事名が違うときや画像を替えたいときは `tools/image_sources.json` に書いて `--redo` します。値は、記事名、`File:画像名`、`null`（付けない）、または説明付きの `{"title": 記事名, "note": 日本語, "note_en": 英語}` です。
- 使うのはパブリックドメイン・CC0・CC BY・CC BY-SA の画像だけです。作者とライセンスは画面にも出るので、消さないでください。

| img の欄 | 中身 |
|---|---|
| file, w, h | ファイルの場所と大きさ |
| by, lic, lic_url | 作者・ライセンス名・ライセンスの URL |
| page | Wikimedia Commons の元のページ |
| note, note_en | （任意）何の画像かの説明 |
