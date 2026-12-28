"""data.json をチェックする。

使い方:
  python tools/check_data.py            ... チェックだけする
  python tools/check_data.py --fix      ... 年順の並べ替えと書式の整形をして保存する
  python tools/check_data.py 別の.json  ... 別のファイルをチェックする
"""
import argparse
import sys

import datafile


def main():
    datafile.setup_console()
    ap = argparse.ArgumentParser(description="data.json をチェックする")
    ap.add_argument("path", nargs="?", default=datafile.DEFAULT_PATH, help="チェックする JSON ファイル")
    ap.add_argument("--fix", action="store_true", help="年順に並べ替え、書式を整えて保存する")
    args = ap.parse_args()

    try:
        data = datafile.load(args.path)
    except (OSError, ValueError) as e:
        print("読み込めませんでした:", e)
        return 1

    counts = {t: sum(1 for o in data.get("items", []) if o.get("type") == t) for t in datafile.ITEM_TYPES}
    print(f"{args.path}: 地域 {len(data.get('regions', []))}・文明 {len(data.get('civs', []))}・"
          f"出来事 {counts['event']}・人物 {counts['person']}・しくみ {counts['system']}・"
          f"詳しい説明 {sum(1 for o in data.get('items', []) if o.get('more'))}/{len(data.get('items', []))}・"
          f"つながり {len(data.get('links', []))}・旅 {len(data.get('tours', []))}")

    errors, warnings = datafile.validate(data)
    ok = datafile.report(errors, warnings)

    if args.fix:
        if not ok:
            print("エラーがあるので保存しませんでした。先にエラーを直してください。")
            return 1
        datafile.save(data, args.path)
        print("年順に並べ替えて保存しました。")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
