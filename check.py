"""Check a country folder before you upload it.   python check.py LBN

MEC 526 Renewable Energy. Dr. Muhammad Saeed, saeed.aarib@gmail.com
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
FILES = ["score.tif", "map.png", "map.json", "summary.json", "sites.geojson"]
NEED = {"solar": {"boundary", "solar", "elevation", "landcover", "osm"},
        "wind": {"boundary", "wind", "elevation", "landcover", "osm"},
        "hydro": {"boundary", "rivers", "elevation", "osm"},
        "storage": {"boundary", "elevation", "landcover", "osm"},
        "geothermal": {"boundary", "heatflow", "hot_springs", "solar", "landcover", "osm"},
        "biomass": {"boundary", "crops", "landcover", "osm"},
        "hydrogen": {"boundary", "solar", "wind", "nasa_power", "coast", "osm"}}
MAX_MB = 20


def check(iso3):
    d, bad = ROOT / "countries" / iso3, []
    if not (d / "settings.yaml").exists():
        return [f"{iso3}: no such country folder"]
    for p in d.rglob("*"):
        if p.is_file() and p.stat().st_size > MAX_MB * 1e6:
            bad.append(f"{p.relative_to(ROOT)} is larger than {MAX_MB} MB. Keep raw data in your Google Drive")
    have = set()
    if (d / "sources.csv").exists():
        have = {r["key"] for r in csv.DictReader(open(d / "sources.csv", encoding="utf-8"))}
    for t in [x for x in d.iterdir() if x.is_dir() and x.name != "article"]:
        miss = [f for f in FILES if not (t / f).exists()]
        if miss:
            bad.append(f"{iso3}/{t.name}: missing {', '.join(miss)}")
            continue
        for k in sorted(NEED.get(t.name, set()) - have):
            bad.append(f"{iso3}/{t.name}: source '{k}' is not in sources.csv")
        s = json.load(open(t / "summary.json"))
        w = s.get("weights", {})
        if w and abs(sum(w.values()) - 1) > 1e-6:
            bad.append(f"{iso3}/{t.name}: the weights add up to {sum(w.values()):.3f}, not 1")
        if not s.get("reason_for_weights", "").strip():
            bad.append(f"{iso3}/{t.name}: write why you chose these weights (reason_for_weights)")
        if not json.load(open(t / "sites.geojson"))["features"]:
            bad.append(f"{iso3}/{t.name}: no sites found")
    return bad


def only_one_country(paths):
    ok = {p.name for p in (ROOT / "countries").iterdir() if p.is_dir()}
    seen, bad = set(), []
    for p in paths:
        part = p.strip().strip('"').split("/")
        if len(part) >= 3 and part[0] == "countries" and part[1] in ok and part[2] != "settings.yaml":
            seen.add(part[1])
        else:
            bad.append(f"{p.strip()}: this file is not part of your results. Upload only your folder into countries")
    if len(seen) > 1:
        bad.append("Files of more than one country: " + ", ".join(sorted(seen)))
    return bad


if __name__ == "__main__":
    if sys.argv[1:2] == ["--changed"]:
        problems = only_one_country([x for x in open(sys.argv[2], encoding="utf-8") if x.strip()])
        print("\n".join(problems) if problems else "Only one country folder is changed: good")
        sys.exit(bool(problems))
    todo = sys.argv[1:] or [p.name for p in (ROOT / "countries").iterdir() if p.is_dir()]
    problems = [b for i in todo for b in check(i)]
    print("\n".join(problems) if problems else "All checks passed: " + ", ".join(sorted(todo)))
    sys.exit(bool(problems))
