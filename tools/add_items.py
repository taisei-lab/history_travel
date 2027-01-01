"""CSV に書いた出来事・人物を data.json に追加する。

使い方:
  python tools/add_items.py 追加分.csv            ... チェックして問題なければ追加・保存
  python tools/add_items.py 追加分.csv --dry-run  ... 保存せず、結果だけ表示

CSV の列（1行目は見出し）:
  type     event（出来事）か person（人物）か system（しくみ＝長く続いた制度や経済）
  civ      文明ID（data.json の civs の id。例: rome, han）
  year     年。紀元前はマイナス（前44年 → -44）。人物は生年
  year2    人物の没年、しくみの終わりの年（出来事、存命の人物、今も続くしくみは空）
  name     名前
  approx   year が推定なら 1（それ以外は空）
  approx2  year2 が推定なら 1
  desc     説明文
  （任意）place, lat, lon  都と違う場所なら、地名と緯度・経度（例: 関ヶ原, 35.37, 136.47）。
                          書かなければ、地図ではその年の文明の都に表示される
  （任意）name_en, desc_en, place_en  英語表示用の名前・説明・地名。空なら英語表示でも日本語で出る
  （任意）also  しくみが続いた・関わったほかの文明ID。空白で区切る（例: tang song yuan）
  （任意）more, more_en  解説（くわしい文章）と、その英語
  （任意）src  解説の出典。「記事名|URL」。2つ以上は ; で区切る
"""
import argparse
import csv
import sys

import datafile

COLUMNS = ["type", "civ", "year", "year2", "name", "approx", "approx2", "desc"]  # 必須の列（place, lat, lon, name_en, desc_en, place_en, more, more_en, src, also は任意）


TYPE_JA = {"event": "出来事", "person": "人物", "system": "しくみ"}


def read_csv(path):
    """UTF-8（BOM 付き可）で読み、だめなら Excel がよく使う Shift-JIS で読む。"""
    for enc in ("utf-8-sig", "cp932"):
        try:
            with open(path, encoding=enc, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise ValueError("文字コードを判別できませんでした（UTF-8 で保存してください）")


def to_item(row, line):
    """CSV の1行を data.json の項目にする。書き方の問題は ValueError で知らせる。"""
    def text(k):
        return (row.get(k) or "").strip()

    def year(k):
        v = text(k)
        try:
            return int(v)
        except ValueError:
            raise ValueError(f"{line}行目: {k} \"{v}\" は整数ではありません") from None

    def flag(k):
        v = text(k).lower()
        if v in ("", "0", "false", "no"):
            return False
        if v in ("1", "true", "yes", "頃", "○"):
            return True
        raise ValueError(f"{line}行目: {k} は 1 か空にしてください（今は \"{v}\"）")

    item = {"type": text("type"), "civ": text("civ"), "year": year("year")}
    if text("also"):
        item["also"] = text("also").split()
    if text("year2"):
        item["year2"] = year("year2")
    item["name"] = text("name")
    if not item["name"]:
        raise ValueError(f"{line}行目: name が空です")
    if text("name_en"):
        item["name_en"] = text("name_en")
    if flag("approx"):
        item["approx"] = True
    if flag("approx2"):
        item["approx2"] = True
    if text("place") or text("lat") or text("lon"):
        try:
            item["place"], item["lat"], item["lon"] = text("place") or "（地名なし）", float(text("lat")), float(text("lon"))
        except ValueError:
            raise ValueError(f"{line}行目: lat / lon は数値で両方書いてください") from None
        if text("place_en"):
            item["place_en"] = text("place_en")
    item["desc"] = text("desc")
    if text("desc_en"):
        item["desc_en"] = text("desc_en")
    for k in ("more", "more_en"):
        if text(k):
            item[k] = text(k)
    if text("src"):
        parts = [s.rsplit("|", 1) for s in text("src").split(";") if s.strip()]
        if any(len(p) != 2 for p in parts):
            raise ValueError(f"{line}行目: src は「記事名|URL」の形で書いてください")
        item["src"] = [{"title": a.strip(), "url": b.strip()} for a, b in parts]
    return item


def main():
    datafile.setup_console()
    ap = argparse.ArgumentParser(description="CSV の項目を data.json に追加する")
    ap.add_argument("csv", help="追加する項目を書いた CSV ファイル")
    ap.add_argument("--data", default=datafile.DEFAULT_PATH, help="追加先の JSON（既定: data.json）")
    ap.add_argument("--dry-run", action="store_true", help="保存せずに結果だけ表示する")
    args = ap.parse_args()

    try:
        rows = read_csv(args.csv)
    except (OSError, ValueError) as e:
        print("CSV を読み込めませんでした:", e)
        return 1
    if rows and set(COLUMNS) - set(rows[0].keys()):
        print("CSV の見出しが足りません:", ", ".join(c for c in COLUMNS if c not in rows[0]))
        print("1行目は次のようにしてください:", ",".join(COLUMNS))
        return 1

    new, problems = [], []
    for i, row in enumerate(rows, start=2):  # 1行目は見出しなので、データは2行目から
        if not any((v or "").strip() for v in row.values()):
            continue  # 空行は飛ばす
        try:
            new.append(to_item(row, i))
        except ValueError as e:
            problems.append(str(e))
    if problems:
        for p in problems:
            print("  エラー:", p)
        print("CSV に書き方の問題があるので、何も追加しませんでした。")
        return 1
    if not new:
        print("追加する行がありません。")
        return 0

    data = datafile.load(args.data)
    before = len(data["items"])
    data["items"].extend(new)
    data["items"].sort(key=lambda o: o["year"])  # 保存時と同じく年順にしてからチェックする
    print(f"追加する項目 {len(new)} 件:")
    for o in new:
        years = datafile.fy(o["year"]) + (f"〜{datafile.fy(o['year2'])}" if "year2" in o else "〜現在" if o["type"] in ("system", "person") else "")
        print(f"  + {o['name']}（{years}・{o['civ']}・{TYPE_JA.get(o['type'], o['type'])}）")

    errors, warnings = datafile.validate(data)
    ok = datafile.report(errors, warnings)
    if not ok:
        print("エラーがあるので、data.json は変更していません。")
        return 1
    if args.dry_run:
        print(f"--dry-run なので保存していません（保存すると {before} 件 → {len(data['items'])} 件）。")
        return 0
    datafile.save(data, args.data)
    print(f"保存しました: {before} 件 → {len(data['items'])} 件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
