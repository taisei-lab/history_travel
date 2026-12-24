"""人物・出来事の画像を Wikimedia Commons から集め、images/ に保存して data.json に書き込む。

使い方:
  python tools/fetch_images.py                    ... 画像のない人物すべて
  python tools/fetch_images.py --type event       ... 画像のない出来事すべて（system でしくみ）
  python tools/fetch_images.py --redo "japan:空海" ... 指定した項目だけ取り直す（いくつでも並べられる）
  python tools/fetch_images.py --dry-run          ... 調べるだけで、保存しない

英語版 Wikipedia の記事（name_en と同じ名前）の代表画像を使う。
記事名が違うときや、別の画像を使いたいときは image_sources.json に書く。
パブリックドメイン・CC0・CC BY・CC BY-SA 以外の画像は使わない。標準ライブラリだけで動く。
"""
import argparse
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import datafile

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
SOURCES = Path(__file__).resolve().parent / "image_sources.json"
WIKI = "https://en.wikipedia.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
WIDTH = 330  # 保存する画像の幅（Wikimedia が用意している大きさ）
BATCH = 40   # 1回の問い合わせでまとめて調べる件数
OK_LICENSE = re.compile(r"^(public domain|pd\b|cc0|no restrictions|cc by(-sa)? \d)", re.I)
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp"}


def get(url):
    """URL を読む。混んでいると言われたら、待ってからやり直す。"""
    req = urllib.request.Request(url, headers={"User-Agent": "history-image-fetcher/1.0 (python-urllib)"})
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read(), r.headers.get_content_type()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or wait is None:
                raise
            time.sleep(wait)


def api(base, titles, **params):
    """MediaWiki の API を呼び、「渡した名前 → ページ」の辞書を返す。"""
    out = {}
    for i in range(0, len(titles), BATCH):
        part = titles[i:i + BATCH]
        q = {"action": "query", "format": "json", "formatversion": 2, "titles": "|".join(part), **params}
        res = json.loads(get(base + "?" + urllib.parse.urlencode(q))[0])["query"]
        moved = {m["from"]: m["to"] for k in ("normalized", "redirects") for m in res.get(k, [])}
        pages = {p["title"]: p for p in res.get("pages", [])}
        for t in part:
            to, seen = t, set()
            while to in moved and to not in seen:
                seen.add(to)
                to = moved[to]
            out[t] = pages.get(to, {})
        time.sleep(1)
    return out


def plain(s):
    """HTML のタグと、画面に出ない部分を取り除く。"""
    s = re.sub(r'<(\w+)[^>]*display:\s*none[^>]*>.*?</\1>', "", s or "", flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def slug(o):
    s = unicodedata.normalize("NFKD", o.get("name_en") or "").encode("ascii", "ignore").decode()
    return o["civ"] + "-" + re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    datafile.setup_console()
    ap = argparse.ArgumentParser(description="項目の画像を Wikimedia Commons から集める")
    ap.add_argument("--type", choices=datafile.ITEM_TYPES, default="person")
    ap.add_argument("--redo", nargs="+", metavar="文明ID:名前", help="この項目だけ取り直す")
    ap.add_argument("--dry-run", action="store_true", help="調べるだけで保存しない")
    args = ap.parse_args()

    data = datafile.load()
    # 項目 → 記事名 か "File:画像名"。null なら画像を付けない。
    # 何の画像かを書きたいときは {"title": 記事名, "note": 日本語, "note_en": 英語}
    src = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {}
    items = {f"{o['civ']}:{o['name']}": o for o in data["items"]}
    if args.redo:
        unknown = [k for k in args.redo if k not in items]
        if unknown:
            print("この項目はありません:", "、".join(unknown))
            return 1
        targets = args.redo
    else:
        targets = [k for k, o in items.items() if o["type"] == args.type and "img" not in o]
    notes = {k: {n: v[n] for n in ("note", "note_en") if n in v} for k, v in src.items() if isinstance(v, dict)}
    src = {k: v["title"] if isinstance(v, dict) else v for k, v in src.items()}
    want = {k: src.get(k, items[k].get("name_en")) for k in targets}
    skipped = {k: "画像を付けない設定" for k, v in want.items() if not v}
    want = {k: v for k, v in want.items() if v}

    # 1. 記事 → 代表画像のファイル名
    arts = sorted({v for v in want.values() if not v.startswith("File:")})
    pages = api(WIKI, arts, redirects=1, prop="pageimages", piprop="name", pilicense="free", pilimit=50)
    files = {}
    for k, v in want.items():
        name = v if v.startswith("File:") else pages[v].get("pageimage")
        if name:
            files[k] = name if name.startswith("File:") else "File:" + name.replace("_", " ")
        else:
            skipped[k] = f"記事「{v}」に使える画像がない"

    # 2. ファイル → 作者・ライセンス・縮小版の URL
    infos = api(COMMONS, sorted(set(files.values())), prop="imageinfo",
                iiprop="extmetadata|url|mime|size", iiurlwidth=WIDTH, iiextmetadatalanguage="en",
                iiextmetadatafilter="LicenseShortName|LicenseUrl|Artist|Attribution|Credit")

    # 3. 使ってよい画像かを確かめる
    plan = {}
    for k, f in files.items():
        ii = (infos[f].get("imageinfo") or [None])[0]
        if not ii:
            skipped[k] = f"{f} が Commons にない"
            continue
        meta = {n: plain(m.get("value")) for n, m in ii.get("extmetadata", {}).items()}
        lic = meta.get("LicenseShortName", "")
        by = meta.get("Attribution") or meta.get("Artist") or ""
        # 作者の欄が空でも、出典の欄に「自分で撮影」以外の名前があればそれを使う
        if not by and lic.lower().startswith("cc by") and len(meta.get("Credit", "")) < 120:
            by = re.sub(r"^own work$", "", meta.get("Credit", ""), flags=re.I)
        if not OK_LICENSE.match(lic):
            skipped[k] = f"ライセンス「{lic or '不明'}」は使わない（{f}）"
            continue
        if lic.lower().startswith("cc by") and not by:
            skipped[k] = f"作者名が分からない（{f}）"
            continue
        # 元の画像が小さいときは、縮小版ではなく元の画像がそのまま届く
        small = ii["width"] <= WIDTH
        w, h = (ii["width"], ii["height"]) if small else (ii["thumbwidth"], ii["thumbheight"])
        img = {"file": "", "w": w, "h": h, "by": by, "lic": lic,
               "lic_url": meta.get("LicenseUrl", "").replace("http://", "https://"), "page": ii["descriptionurl"], **notes.get(k, {})}
        plan[k] = (f, ii["thumburl"], img)

    # 4. 画像を取って保存（相手に負担をかけないよう、同時に3つまで）
    done = 0
    with ThreadPoolExecutor(3) as pool:
        bodies = {} if args.dry_run else {k: pool.submit(get, p[1]) for k, p in plan.items()}
        for k, (f, _, img) in plan.items():
            if not args.dry_run:
                try:
                    body, mime = bodies[k].result()
                except OSError as e:
                    skipped[k] = f"画像を取れなかった（{f}: {e}）"
                    continue
                if mime not in EXT:
                    skipped[k] = f"画像の形式 {mime} は使えない（{f}）"
                    continue
                img["file"] = "images/" + slug(items[k]) + EXT[mime]
                if any(o is not items[k] and o.get("img", {}).get("file") == img["file"] for o in data["items"]):
                    skipped[k] = f"ファイル名 {img['file']} がほかの項目と重なる"
                    continue
                old = items[k].get("img")
                if old:
                    (ROOT / old["file"]).unlink(missing_ok=True)
                IMAGES.mkdir(exist_ok=True)
                (ROOT / img["file"]).write_bytes(body)
            items[k]["img"] = img
            done += 1
            print(f"  + {k} ← {f}（{img['lic']}）", flush=True)

    for k, why in skipped.items():
        print(f"  - {k}: {why}")
    print(f"画像あり {done} 件、なし {len(skipped)} 件")
    if args.dry_run:
        print("--dry-run なので保存していません。")
    elif done:
        datafile.save(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
