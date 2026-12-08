"""Copy the official 10-Year Treasury par yield from treasury.gov into data/10y.json.

Run by the GitHub Action in .github/workflows/update.yml. Standard library only.
The file only changes when Treasury publishes a new day, so commits happen once per business day.
"""
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

SOURCE = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
          "?data=daily_treasury_yield_curve&field_tdr_date_value={year}")
OUT = pathlib.Path(__file__).parent / "data" / "10y.json"


def read_year(year):
    req = urllib.request.Request(SOURCE.format(year=year), headers={"User-Agent": "treasury-rate-feed"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        root = ET.fromstring(resp.read())
    rows = []
    for el in root.iter():
        if not el.tag.endswith("}properties"):
            continue
        vals = {child.tag.split("}")[-1]: (child.text or "").strip() for child in el}
        date, raw = vals.get("NEW_DATE", "")[:10], vals.get("BC_10YEAR", "")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) and raw:
            value = float(raw)
            if 0 <= value < 30:
                rows.append({"date": date, "value": value})
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def main():
    year = datetime.now(timezone.utc).year
    rows = read_year(year) or read_year(year - 1)
    if not rows:
        sys.exit("No 10-year observations found")
    latest = rows[0]
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    if old.get("date") == latest["date"] and old.get("value") == latest["value"]:
        print("No change:", latest)
        return
    if old.get("date") and latest["date"] < old["date"]:
        sys.exit(f"Refusing to go backwards: {latest} < {old}")
    data = {
        "series": "10-Year U.S. Treasury par yield (BC_10YEAR)",
        "date": latest["date"],
        "value": latest["value"],
        "source": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve",
        "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print("Updated:", data)


if __name__ == "__main__":
    main()
