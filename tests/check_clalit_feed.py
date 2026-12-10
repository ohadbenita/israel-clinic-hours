# tests/check_clalit_feed.py
"""Look up one public branch in Clalit's NearMe feed without a Home Assistant install."""

import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

SOURCE = "https://nearme.clalit.co.il/c.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code", help="The clinic code at the end of its NearMe link")
    args = parser.parse_args()
    try:
        with urlopen(SOURCE, timeout=30) as response:
            payload = json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as err:
        raise SystemExit(f"Could not read {SOURCE}: {err}") from err

    columns = payload["m"]
    for values in payload["u"]:
        row = dict(zip(columns, values, strict=False))
        if str(row.get("code")) == args.code:
            print(json.dumps(row, ensure_ascii=False, indent=2))
            return
    raise SystemExit(f"Clinic {args.code} was absent from {len(payload['u'])} public records")


if __name__ == "__main__":
    main()
