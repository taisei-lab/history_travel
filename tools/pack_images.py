"""images/ の画像を、文明ごとに1つの JSON ファイルにまとめる（imgpack/）。

アーティファクトは1つの版に入れられるファイルが512個までなので、
画像を1枚ずつ送るとすぐに上限をこえてしまう。そこで、文明ごとにまとめて送る。
- imgpack/<文明>-<番号>.json … {"images/xxx.jpg": "data:image/jpeg;base64,...", ...}
  スマホで1枚見るのに大きなファイルを読まずにすむよう、1ファイル約1.5MBまでに分ける。
- imgpack/index.json … {"images/xxx.jpg": "<文明>-<番号>", ...}（どの画像がどのファイルにあるか）

index.html は imgpack/ があればそこから画像を読み、
なければ images/ の画像をそのまま使う。だから手元で見るだけならこのスクリプトは要らない。
アーティファクトを更新する前に毎回実行すること（古いまとめが残らないよう、作り直す）。

使い方:  python tools/pack_images.py
"""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "imgpack"
LIMIT = 1_500_000  # 1ファイルの大きさの目安（文字数）
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
        ".gif": "image/gif", ".webp": "image/webp"}


def main():
    data = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
    packs = {}  # 文明 → {画像のパス: data URI}
    for it in data["items"]:
        img = it.get("img")
        if not img:
            continue
        f = img["file"]
        p = ROOT / f
        uri = f"data:{MIME[p.suffix.lower()]};base64," + base64.b64encode(p.read_bytes()).decode("ascii")
        packs.setdefault(it["civ"], {})[f] = uri

    # 前のまとめを消してから作り直す（OneDrive がフォルダごとの削除を拒むことがあるので、中の .json だけ消す）
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    index, files, total = {}, 0, 0

    def write(name, d):
        nonlocal files, total
        s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
        (OUT / f"{name}.json").write_text(s, encoding="utf-8")
        index.update({f: name for f in d})
        files += 1
        total += len(s)

    for civ, d in sorted(packs.items()):
        part, size, num = {}, 0, 0
        for f, uri in d.items():
            if part and size + len(uri) > LIMIT:
                write(f"{civ}-{num}", part)
                part, size, num = {}, 0, num + 1
            part[f] = uri
            size += len(uri)
        write(f"{civ}-{num}", part)
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = sum(len(d) for d in packs.values())
    print(f"画像 {n} 枚を {files} ファイルにまとめた（合計 {total / 1e6:.1f} MB）→ {OUT.name}/")


if __name__ == "__main__":
    main()
