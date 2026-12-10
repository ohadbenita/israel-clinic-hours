# tests/check_clalit_feed.py
"""Read a public NearMe download, export every ID, or rebuild the offline catalogue."""

import argparse
import csv
import gzip
import json
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

SOURCE = "https://nearme.clalit.co.il/c.json"
COLUMNS = ["code", "title", "categories", "status", "address", "time"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="Read a local JSON or .json.gz feed instead of downloading")
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("code", nargs="?", help="Print the source record for this clinic code")
    output.add_argument("--ids", action="store_true", help="Write the full branch ID, name and city index as CSV")
    output.add_argument("--bundle", type=Path, help="Write a compact fallback with only the fields used by HA")
    args = parser.parse_args()
    try:
        if args.file:
            with (gzip.open if args.file.suffix == ".gz" else open)(args.file, "rt", encoding="utf-8-sig") as source:
                payload = json.load(source)
        else:
            with urlopen(SOURCE, timeout=30) as response:
                payload = json.load(response)
        rows = [dict(zip(payload["m"], values, strict=False)) for values in payload["u"]]
        if not rows or len({str(row["code"]) for row in rows}) != len(rows):
            raise ValueError("Expected one record per clinic code")
        rows.sort(key=lambda row: int(row["code"]))
    except (OSError, URLError, ValueError, KeyError, TypeError) as err:
        raise SystemExit(f"Could not read the Clalit directory: {err}") from err

    if args.ids:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["code", "title", "city", "category_code"])
        for row in rows:
            writer.writerow([row["code"], " ".join(row["title"].split()), row["address"][0], row["categories"]])
    elif args.bundle:
        data = {"m": COLUMNS, "u": [[row[key] for key in COLUMNS] for row in rows]}
        encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        args.bundle.write_bytes(gzip.compress(encoded, compresslevel=9, mtime=0))
    else:
        for row in rows:
            if str(row["code"]) == args.code:
                print(json.dumps(row, ensure_ascii=False, indent=2))
                return
        raise SystemExit(f"Clinic {args.code} was absent from {len(rows)} public records")


if __name__ == "__main__":
    main()
