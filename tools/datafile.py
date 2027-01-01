"""data.json の読み書きと検証をまとめた共通モジュール。

check_data.py と add_items.py から使う。標準ライブラリだけで動く。
"""
import json
import sys
from pathlib import Path

# data.json の既定の場所（このファイルの1つ上のフォルダ）
DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data.json"

# 項目を書き出すときのキーの順番
# name_en / place_en / desc_en / more_en は英語表示用（なければ日本語で表示される）
# more は解説（なくてもよい）。src は解説の出典
ITEM_KEYS = ["type", "civ", "also", "year", "year2", "name", "name_en", "approx", "approx2",
             "place", "place_en", "lat", "lon", "desc", "desc_en", "more", "more_en", "src", "img"]


# 解説（more）の長さの目安
MORE_MIN, MORE_MAX, MORE_EN_MAX = 160, 240, 110
# 項目の種類（event: 出来事、person: 人物、system: しくみ＝長く続いた制度や経済）
ITEM_TYPES = ("event", "person", "system")

# 「今も続く」国（end が null）を比べるときに使う、十分に先の年
FAR = 9999
# 没年のない人物は「存命」とみなす。これより前の生まれなら、没年の書き忘れとしてエラーにする
LIVING_FROM = 1925


def civ_end(c):
    """国の終わりの年。今も続く国（end が null）は FAR を返す。"""
    return FAR if c["end"] is None else c["end"]


def setup_console():
    """Windows のコンソールでも日本語が化けないようにする。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def load(path=DEFAULT_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _ordered(item):
    """キーを ITEM_KEYS の順に並べ、知らないキーは後ろに残す。"""
    out = {k: item[k] for k in ITEM_KEYS if k in item}
    out.update({k: v for k, v in item.items() if k not in ITEM_KEYS})
    return out


def _lines(records):
    return ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in records)


def _tour(t):
    """旅は、1行目に題名など、その下に項目を1件1行で書く。"""
    head = json.dumps({k: v for k, v in t.items() if k != "steps"}, ensure_ascii=False)[:-1]
    steps = ",\n".join("    " + json.dumps(s, ensure_ascii=False) for s in t["steps"])
    return "  " + head + ', "steps": [\n' + steps + "\n  ]}"


def dumps(data):
    """1件1行の読みやすい書式にする。items は年順に並べ替える（同じ年は元の順のまま）。"""
    items = sorted(data["items"], key=lambda o: o["year"])
    return (
        '{\n "regions": [\n' + _lines(data["regions"]) +
        '\n ],\n "civs": [\n' + _lines(data["civs"]) +
        '\n ],\n "items": [\n' + _lines([_ordered(o) for o in items]) +
        ('\n ],\n "links": [\n' + _lines(data["links"]) if data.get("links") else "") +
        ('\n ],\n "tours": [\n' + ",\n".join(_tour(t) for t in data["tours"]) if data.get("tours") else "") +
        '\n ]\n}\n'
    )


def save(data, path=DEFAULT_PATH):
    text = dumps(data)
    json.loads(text)  # 念のため、壊れた JSON を書かないことを確かめる
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def fy(y):
    """年を「前44年」「476年」の形にする（メッセージ用）。None は「現在」。"""
    if y is None:
        return "現在"
    return f"前{-y}年" if y < 0 else f"{y}年"


def _check_latlon(obj, label, errors):
    """緯度経度がそろっていて範囲内かを調べる。"""
    has = [k in obj for k in ("lat", "lon")]
    if any(has) and not all(has):
        errors.append(f"{label}: lat と lon は両方書いてください")
        return
    if not any(has):
        return
    la, lo = obj["lat"], obj["lon"]
    if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)):
        errors.append(f"{label}: lat / lon は数値で書いてください")
    elif not (-90 <= la <= 90 and -180 <= lo <= 180):
        errors.append(f"{label}: 緯度は -90〜90、経度は -180〜180 です（今は {la}, {lo}）")


def validate(data):
    """データを調べて (errors, warnings) を返す。どちらも日本語メッセージのリスト。"""
    errors, warnings = [], []

    for key in ("regions", "civs", "items"):
        if not isinstance(data.get(key), list):
            errors.append(f"最上位に \"{key}\" の配列がありません")
    if errors:
        return errors, warnings

    # --- 地域 ---
    region_ids = set()
    for r in data["regions"]:
        rid = r.get("id")
        if not rid or not r.get("name") or not r.get("color"):
            errors.append(f"地域 {r}: id / name / color のどれかがありません")
        if rid in region_ids:
            errors.append(f"地域ID \"{rid}\" が重複しています")
        region_ids.add(rid)

    # --- 文明 ---
    civs = {}
    for c in data["civs"]:
        cid = c.get("id")
        label = f"文明 \"{cid}\""
        missing = [k for k in ("id", "name", "region", "start", "end") if k not in c]
        if missing:
            errors.append(f"{label}: {', '.join(missing)} がありません")
            continue
        if cid in civs:
            errors.append(f"文明ID \"{cid}\" が重複しています")
        civs[cid] = c
        if c["region"] not in region_ids:
            errors.append(f"{label}: 地域ID \"{c['region']}\" は regions にありません")
        if c["start"] == 0 or c["end"] == 0:
            errors.append(f"{label}: 0年はありません（紀元前1年の次は1年）")
        if c["start"] > civ_end(c):
            errors.append(f"{label}: 始まり {fy(c['start'])} が終わり {fy(c['end'])} より後です")
        for e in c.get("eras") or []:
            if len(e) > 1 and e[1] is None and c["end"] is not None:
                errors.append(f"{label}: 時代「{e[2] if len(e) > 2 else '?'}」が今も続くのに、end が {fy(c['end'])} です")
        for k in ("approxStart", "approxEnd"):
            if k in c and not isinstance(c[k], bool):
                errors.append(f"{label}: {k} は true / false で書いてください")
        caps = c.get("capitals")
        if not caps:
            warnings.append(f"{label}: 都 capitals がないので、地図に表示されません")
        else:
            prev = None
            for i, cap in enumerate(caps, 1):
                cl = f"{label} の都{i}「{cap.get('name', '?')}」"
                if not all(k in cap for k in ("from", "name", "lat", "lon")):
                    errors.append(f"{cl}: from / name / lat / lon のどれかがありません")
                    continue
                _check_latlon(cap, cl, errors)
                if prev is not None and cap["from"] <= prev:
                    errors.append(f"{cl}: from は前の都より後の年にしてください")
                prev = cap["from"]
            if "from" in caps[0] and caps[0]["from"] > c["start"]:
                errors.append(f"{label}: 最初の都の from（{fy(caps[0]['from'])}）が文明の始まりより後です")

    # --- 項目（出来事・人物） ---
    seen = set()
    prev_year = None
    unsorted = False
    for n, o in enumerate(data["items"], 1):
        name = o.get("name", "?")
        label = f"項目{n}「{name}」"
        missing = [k for k in ("type", "civ", "year", "name") if k not in o]
        if missing:
            errors.append(f"{label}: {', '.join(missing)} がありません")
            continue
        if not isinstance(o["year"], int) or ("year2" in o and not isinstance(o["year2"], int)):
            errors.append(f"{label}: 年は整数で書いてください（紀元前はマイナス）")
            continue
        if o["type"] not in ITEM_TYPES:
            errors.append(f"{label}: type は {' / '.join(ITEM_TYPES)} のどれかです（今は \"{o['type']}\"）")
        civ = civs.get(o["civ"])
        if civ is None:
            errors.append(f"{label}: 文明ID \"{o['civ']}\" は civs にありません")
        if o["year"] == 0 or o.get("year2") == 0:
            errors.append(f"{label}: 0年はありません（紀元前1年の次は1年）")
        for k in ("approx", "approx2"):
            if k in o and not isinstance(o[k], bool):
                errors.append(f"{label}: {k} は true / false で書いてください")
        if o["type"] == "person":
            if "year2" not in o:
                if o["year"] < LIVING_FROM:
                    errors.append(f"{label}: 没年 year2 がありません（空にできるのは、{LIVING_FROM}年以後に生まれた存命の人物だけです）")
            elif o["year"] > o["year2"]:
                errors.append(f"{label}: 生年 {fy(o['year'])} が没年 {fy(o['year2'])} より後です")
        if o["type"] == "system":
            _check_system(o, label, civs, errors, warnings)
        elif "also" in o:
            errors.append(f"{label}: also を書けるのは、しくみ（system）だけです")
        _check_latlon(o, label, errors)
        if "place" in o and "lat" not in o:
            errors.append(f"{label}: place を書いたときは lat / lon も必要です")
        key = (o["civ"], name)
        if key in seen:
            errors.append(f"{label}: 同じ文明（{o['civ']}）に同じ名前の項目がすでにあります")
        seen.add(key)

        if not o.get("desc"):
            warnings.append(f"{label}: 説明文 desc が空です")
        if civ is not None:
            if o["type"] == "event" and not (civ["start"] <= o["year"] <= civ_end(civ)):
                warnings.append(f"{label}: {fy(o['year'])} は {civ['name']}（{fy(civ['start'])}〜{fy(civ['end'])}）の期間外です")
            if o["type"] == "person" and (o.get("year2", FAR) < civ["start"] or o["year"] > civ_end(civ)):
                warnings.append(f"{label}: 生涯が {civ['name']}（{fy(civ['start'])}〜{fy(civ['end'])}）の期間と重なりません")
        if prev_year is not None and o["year"] < prev_year:
            unsorted = True
        prev_year = o["year"]

    if unsorted:
        warnings.append("items が年順に並んでいません（check_data.py --fix で並べ替えられます）")
    _check_links(data, seen, errors, warnings)
    _check_tours(data, seen, errors, warnings)
    _check_images(data, errors, warnings)
    _check_more(data, errors, warnings)
    _check_english(data, warnings)
    return errors, warnings


def _check_system(o, label, civs, errors, warnings):
    """しくみを調べる。year2 がなければ「今も続く」。also は続いた・関わったほかの文明ID。"""
    end = o.get("year2", FAR)
    if o["year"] > end:
        errors.append(f"{label}: 始まり {fy(o['year'])} が終わり {fy(end)} より後です")
    also = o.get("also", [])
    if not isinstance(also, list):
        errors.append(f"{label}: also は文明IDの配列で書いてください")
        also = []
    if len(set(also)) != len(also) or o["civ"] in also:
        errors.append(f"{label}: also に同じ文明が2回あります（civ に書いた文明は also に書きません）")
    for cid in [o["civ"], *also]:
        c = civs.get(cid)
        if c is None:
            if cid != o["civ"]:  # civ のまちがいは別に知らせている
                errors.append(f"{label}: also の文明ID \"{cid}\" は civs にありません")
        elif end < c["start"] or o["year"] > civ_end(c):
            warnings.append(f"{label}: 期間が {c['name']}（{fy(c['start'])}〜{fy(c['end'])}）と重なりません")


# つながりの種類（cause: きっかけ、influence: 影響、related: 関わり）
LINK_TYPES = ("cause", "influence", "related")


def _check_links(data, item_keys, errors, warnings):
    """つながり links を調べる。from / to は「文明ID:名前」で項目を指す。"""
    links = data.get("links", [])
    if not isinstance(links, list):
        errors.append("links は配列で書いてください")
        return
    keys = {f"{c}:{n}" for c, n in item_keys}
    pairs = set()
    for n, l in enumerate(links, 1):
        label = f"つながり{n}（{l.get('from', '?')} → {l.get('to', '?')}）"
        for k in ("from", "to"):
            if l.get(k) not in keys:
                errors.append(f"{label}: {k} の \"{l.get(k)}\" という項目がありません（「文明ID:名前」で書きます）")
        if l.get("from") == l.get("to"):
            errors.append(f"{label}: from と to が同じです")
        if l.get("type") not in LINK_TYPES:
            errors.append(f"{label}: type は {' / '.join(LINK_TYPES)} のどれかです（今は \"{l.get('type')}\"）")
        if not l.get("note"):
            errors.append(f"{label}: 説明 note がありません")
        pair = (l.get("from"), l.get("to"))
        if pair in pairs:
            errors.append(f"{label}: 同じつながりがすでにあります")
        pairs.add(pair)
        src = l.get("src")
        if not src:
            warnings.append(f"{label}: 出典 src がありません（画面では「出典未確認」と出ます）")
        elif not _src_ok(src):
            errors.append(f"{label}: 出典は {{\"title\": 記事名, \"url\": \"https://…\"}} の形で書いてください")


def _check_tours(data, item_keys, errors, warnings):
    """旅 tours を調べる。steps の k は「文明ID:名前」、note は次の項目へのつなぎ（最後の項目では旅のまとめ）。"""
    tours = data.get("tours", [])
    if not isinstance(tours, list):
        errors.append("tours は配列で書いてください")
        return
    keys = {f"{c}:{n}" for c, n in item_keys}
    more = {f"{o.get('civ')}:{o.get('name')}" for o in data["items"] if o.get("more")}
    ids = set()
    for n, t in enumerate(tours, 1):
        label = f"旅{n}「{t.get('name', '?')}」"
        lack = [k for k in ("id", "name", "lead", "steps") if not t.get(k)]
        if lack:
            errors.append(f"{label}: {', '.join(lack)} がありません")
            continue
        if t["id"] in ids:
            errors.append(f"{label}: id \"{t['id']}\" が2回あります")
        ids.add(t["id"])
        if not (t.get("name_en") and t.get("lead_en")):
            warnings.append(f"{label}: 英語 name_en / lead_en がありません")
        if not 6 <= len(t["steps"]) <= 8:
            warnings.append(f"{label}: 項目が {len(t['steps'])} 件です（6〜8件が目安）")
        used = set()
        for s in t["steps"]:
            k = s.get("k")
            if k not in keys:
                errors.append(f"{label}: \"{k}\" という項目がありません（「文明ID:名前」で書きます）")
            elif k not in more:
                warnings.append(f"{label}: 「{k}」に解説 more がありません")
            if k in used:
                errors.append(f"{label}: \"{k}\" が2回あります")
            used.add(k)
            if not s.get("note"):
                errors.append(f"{label}: 「{k}」に文 note がありません")
                continue
            if not s.get("note_en"):
                warnings.append(f"{label}: 「{k}」の文の英語 note_en がありません")
            last = s is t["steps"][-1]
            lo, hi = (60, 140) if last else (30, 90)
            if not lo <= len(s["note"]) <= hi:
                warnings.append(f"{label}: 「{k}」の{'まとめ' if last else 'つなぎ'}が {len(s['note'])} 字です（{lo}〜{hi}字が目安）")


def _check_images(data, errors, warnings):
    """画像 img を調べる。ファイルは data.json と同じフォルダの images/ に置く。"""
    used = set()
    for o in data["items"]:
        img = o.get("img")
        if img is None:
            continue
        label = f"「{o.get('name', '?')}」の画像"
        lack = [k for k in ("file", "w", "h", "lic", "page") if not img.get(k)]
        if lack:
            errors.append(f"{label}: {', '.join(lack)} がありません")
            continue
        used.add(img["file"])
        if not (DEFAULT_PATH.parent / img["file"]).is_file():
            errors.append(f"{label}: ファイル {img['file']} がありません")
        if not str(img["page"]).startswith("https://"):
            errors.append(f"{label}: 元のページ page は https:// で始まる URL で書いてください")
        if img["lic"].lower().startswith("cc by") and not (img.get("by") and img.get("lic_url")):
            errors.append(f"{label}: {img['lic']} の画像には作者 by とライセンスの URL lic_url が必要です")
        if img.get("note") and not img.get("note_en"):
            warnings.append(f"{label}: 説明の英語 note_en がありません")
    folder = DEFAULT_PATH.parent / "images"
    rest = sorted(f.name for f in folder.glob("*") if f"images/{f.name}" not in used) if folder.is_dir() else []
    if rest:
        warnings.append(f"使われていない画像 {len(rest)}件: {'、'.join(rest[:5])}")


def _src_ok(src):
    """出典が [{"title": 記事名, "url": "https://…"}] の形か。"""
    return isinstance(src, list) and all(
        isinstance(s, dict) and s.get("title") and str(s.get("url", "")).startswith("https://") for s in src)


def _check_more(data, errors, warnings):
    """解説 more の長さ（日本語は字数、英語は語数）と、その出典 src を調べる。"""
    for o in data["items"]:
        label = f"「{o.get('name')}」"
        src = o.get("src")
        if src is not None and not _src_ok(src):
            errors.append(f"{label}: 出典は [{{\"title\": 記事名, \"url\": \"https://…\"}}] の形で書いてください")
        if not o.get("more"):
            continue
        n, w = len(o["more"]), len((o.get("more_en") or "").split())
        # 短いことを知らせるのは、出典 src のあるもの（書き直したもの）だけ
        if n > MORE_MAX or (src and n < MORE_MIN):
            warnings.append(f"{label}: 解説 more が{n}字です（{MORE_MIN}〜{MORE_MAX}字に）")
        if w > MORE_EN_MAX:
            warnings.append(f"{label}: 解説 more_en が{w}語です（{MORE_EN_MAX}語まで）")


def _check_english(data, warnings):
    """英語表示用の欄（name_en など）が欠けているものを、種類ごとにまとめて注意として出す。"""
    lack = {"地域": [], "文明": [], "時代名": [], "都": [], "項目の名前": [], "項目の説明": [], "詳しい説明": [], "項目の場所": [], "つながりの説明": []}
    for r in data["regions"]:
        if not r.get("name_en"):
            lack["地域"].append(r.get("name", "?"))
    for c in data["civs"]:
        if not c.get("name_en"):
            lack["文明"].append(c.get("name", "?"))
        for e in c.get("eras") or []:
            if len(e) < 4 or not e[3]:
                lack["時代名"].append(f"{c.get('name', '?')}の{e[2] if len(e) > 2 else '?'}")
        for cap in c.get("capitals") or []:
            if not cap.get("name_en"):
                lack["都"].append(cap.get("name", "?"))
    for o in data["items"]:
        name = o.get("name", "?")
        if not o.get("name_en"):
            lack["項目の名前"].append(name)
        if o.get("desc") and not o.get("desc_en"):
            lack["項目の説明"].append(name)
        if o.get("more") and not o.get("more_en"):
            lack["詳しい説明"].append(name)
        if o.get("more_en") and not o.get("more"):
            warnings.append(f"「{name}」: more_en があるのに、日本語の詳しい説明 more がありません")
        if o.get("place") and not o.get("place_en"):
            lack["項目の場所"].append(name)
    for l in data.get("links") or []:
        if l.get("note") and not l.get("note_en"):
            lack["つながりの説明"].append(f"{l.get('from')} → {l.get('to')}")
    for kind, names in lack.items():
        if names:
            more = f" ほか{len(names) - 5}件" if len(names) > 5 else ""
            warnings.append(f"英語がない{kind} {len(names)}件（英語表示では日本語のまま出ます）: {'、'.join(names[:5])}{more}")


def report(errors, warnings):
    """結果を表示する。エラーがなければ True。"""
    for e in errors:
        print("  エラー:", e)
    for w in warnings:
        print("  注意  :", w)
    print(f"エラー {len(errors)} 件、注意 {len(warnings)} 件")
    return not errors
