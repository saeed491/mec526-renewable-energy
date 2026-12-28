"""Open data downloads. Every file is cached, and every download is written to sources.csv.

If a download fails, the message says which file to fetch by hand and where to put it.
"""
import csv
import datetime as dt
import gzip
import math
import os
import time
import zipfile
from pathlib import Path

import geopandas as gpd
import requests

UA = {"User-Agent": "MEC526-energy-atlas (university course)"}
SOURCES = {
    "boundary": ("geoBoundaries (gbOpen, ADM0)", "https://www.geoboundaries.org", "see the licence of the country file"),
    "solar": ("Global Solar Atlas 2, Solargis / World Bank Group", "https://globalsolaratlas.info/download", "CC BY 4.0"),
    "wind": ("Global Wind Atlas 4.0, Technical University of Denmark (DTU), World Bank Group", "https://globalwindatlas.info", "CC BY 4.0"),
    "elevation": ("Copernicus DEM GLO-90", "https://registry.opendata.aws/copernicus-dem/", "free, credit required"),
    "landcover": ("ESA WorldCover 2021 v200", "https://esa-worldcover.org", "CC BY 4.0"),
    "nasa_power": ("NASA POWER, hourly DNI and air temperature", "https://power.larc.nasa.gov", "free, credit required"),
    "rivers": ("HydroRIVERS 1.0, HydroSHEDS, Lehner and Grill (2013)", "https://www.hydrosheds.org/products/hydrorivers", "HydroSHEDS licence, free, credit required"),
    "river_flow": ("GloFAS v4 (Copernicus) through Open-Meteo, daily river flow", "https://open-meteo.com/en/docs/flood-api", "CC BY 4.0, free for study"),
    "heatflow": ("Global Heat Flow Database 2024, version 2026.03, International Heat Flow Commission", "https://doi.org/10.5880/fidgeo.2024.014", "CC BY 4.0"),
    "hot_springs": ("OpenStreetMap contributors, natural=hot_spring", "https://www.openstreetmap.org/copyright", "ODbL"),
    "crops": ("FAO, crop production, processed by Our World in Data", "https://ourworldindata.org/grapher/wheat-production", "CC BY 4.0"),
    "coast": ("Natural Earth 1:10m coastline", "https://www.naturalearthdata.com", "public domain"),
    "osm": ("OpenStreetMap contributors", "https://www.openstreetmap.org/copyright", "ODbL"),
}


def log_source(folder, key, files, date=None):
    """Add one line to sources.csv (what, where from, when, licence)."""
    p = Path(folder) / "sources.csv"
    new = not p.exists()
    name, url, lic = SOURCES[key]
    rows = [] if new else list(csv.reader(open(p, encoding="utf-8")))
    if any(r and r[0] == key and r[4] == files for r in rows):
        return
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["key", "source", "link", "licence", "file", "date"])
        w.writerow([key, name, url, lic, files, date or dt.date.today().isoformat()])


def fetch(url, out, tries=3, timeout=300):
    out = Path(out)
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=True)
            r.raise_for_status()
            tmp = out.with_suffix(out.suffix + ".part")
            with open(tmp, "wb") as f:
                for c in r.iter_content(1 << 20):
                    f.write(c)
            tmp.replace(out)
            return out
        except requests.RequestException as e:
            err = e
            if getattr(e.response, "status_code", None) == 404:
                break
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"Download failed: {url}\n{err}")


def boundary(iso3, data, results):
    url = ("https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/"
           f"{iso3}/ADM0/geoBoundaries-{iso3}-ADM0_simplified.geojson")
    p = fetch(url, Path(data) / f"boundary_{iso3}.geojson")
    log_source(results, "boundary", p.name)
    return gpd.read_file(p).to_crs("EPSG:4326")


def solar(name, data, results):
    """Global Solar Atlas country package. Returns {layer: path} for GHI, DNI, PVOUT, TEMP."""
    folder = Path(data) / "solar"
    folder.mkdir(parents=True, exist_ok=True)
    want = ("GHI", "DNI", "PVOUT", "TEMP")

    def find():
        for z in folder.glob("*.zip"):
            with zipfile.ZipFile(z) as f:
                for m in f.namelist():
                    q = Path(m)
                    if q.stem.upper() in want and q.suffix.lower() == ".tif" and "monthly" not in m.lower().split("/")[:-1]:
                        t = folder / f"{q.stem.upper()}.tif"
                        if not t.exists():
                            t.write_bytes(f.read(m))
        return {k: folder / f"{k}.tif" for k in want if (folder / f"{k}.tif").exists()}

    got = find()
    if len(got) < 4:
        a, b = name.replace(" ", "%20"), name.replace(" ", "-")
        for kind in ("LTAym_YearlyMonthlyTotals", "LTAym_AvgDailyTotals"):
            f = f"{b}_GISdata_{kind}_GlobalSolarAtlas-v2_GEOTIFF.zip"
            try:
                fetch(f"https://api.globalsolaratlas.info/download/{a}/{f}", folder / f)
                got = find()
                if len(got) == 4:
                    break
            except (RuntimeError, zipfile.BadZipFile) as e:
                print("automatic download did not work:", str(e).splitlines()[0])
    if len(got) < 4:
        raise RuntimeError(
            f"Please download by hand: https://globalsolaratlas.info/download -> {name} -> GIS data -> GeoTIFF "
            f"(yearly and monthly totals).\nPut the zip file in {folder} and run this cell again.")
    log_source(results, "solar", "GHI, DNI, PVOUT, TEMP")
    return got


def wind(iso3, data, results):
    """Global Wind Atlas maps at 100 m height. Returns {layer: path}."""
    layers = {"SPEED": "wind-speed/100", "WEIBULL_K": "combined-Weibull-k/100", "POWER_DENSITY": "power-density/100",
              "AIR_DENSITY": "air-density/100", "CF_IEC3": "capacity-factor_IEC3"}
    folder, got = Path(data) / "wind", {}
    for k, u in layers.items():
        url = f"https://globalwindatlas.info/api/gis/country/{iso3}/{u}"
        try:
            got[k] = fetch(url, folder / f"{k}.tif")
        except RuntimeError as e:
            raise RuntimeError(f"{str(e).splitlines()[0]}\nOpen {url} in your browser, save the file as {k}.tif in {folder} "
                               "and run this cell again.") from None
    log_source(results, "wind", ", ".join(layers))
    return got


def elevation(bbox, data, results):
    """Copernicus DEM tiles of 1 x 1 degree at 90 m. Sea tiles do not exist and are skipped."""
    w, s, e, n = bbox
    out = []
    for la in range(math.floor(s), math.ceil(n)):
        for lo in range(math.floor(w), math.ceil(e)):
            t = f"Copernicus_DSM_COG_30_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM"
            try:
                out.append(fetch(f"https://copernicus-dem-90m.s3.amazonaws.com/{t}/{t}.tif", Path(data) / "dem" / f"{t}.tif"))
            except RuntimeError as err:
                if "404" not in str(err):
                    raise
    if not out:
        raise RuntimeError("No elevation tiles found for this area.")
    log_source(results, "elevation", f"{len(out)} tiles")
    return out


WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"


def landcover_share(bbox, grid, results, classes, data=None):
    """Share of each cell covered by the given ESA WorldCover classes, read online at about 300 m."""
    import numpy as np
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    label = "-".join(map(str, classes))
    keep = Path(data) / f"landcover_{label}.npz" if data else None
    if keep and keep.exists():
        z = np.load(keep)
        if str(z["classes"]) == label and z["share"].shape == (grid.height, grid.width):
            log_source(results, "landcover", "read online")
            return z["share"]
    w, s, e, n = bbox
    total = np.zeros((grid.height, grid.width), "float32")
    found = 0
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=3):
        for la in range(math.floor(s / 3) * 3, math.ceil(n), 3):
            for lo in range(math.floor(w / 3) * 3, math.ceil(e), 3):
                t = f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
                u = f"{WORLDCOVER}/ESA_WorldCover_10m_2021_v200_{t}_Map.tif"
                r = requests.head(u, headers=UA, timeout=60)
                if r.status_code == 404:                 # open sea: this tile does not exist
                    continue
                r.raise_for_status()
                with rasterio.open("/vsicurl/" + u) as d:
                    k = 32
                    a = d.read(1, out_shape=(d.height // k, d.width // k))
                    tr = d.transform * d.transform.scale(d.width / a.shape[1], d.height / a.shape[0])
                    tmp = np.zeros_like(total)
                    reproject(np.isin(a, classes).astype("float32"), tmp, src_transform=tr, src_crs=d.crs,
                              dst_transform=grid.transform, dst_crs=grid.crs, resampling=Resampling.average)
                total = np.maximum(total, tmp)
                found += 1
    if not found:
        raise RuntimeError("No land cover tiles found for this area.")
    if keep:
        np.savez_compressed(keep, share=total, classes=label)
    log_source(results, "landcover", "read online")
    return total


OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]
QUERIES = {
    "powerlines": 'way["power"="line"]({b});',
    "roads": 'way["highway"~"^(motorway|trunk|primary|secondary)$"]({b});',
    "pipelines": 'way["man_made"="pipeline"]({b});',
    "protected": '(way["boundary"="protected_area"]({b});relation["boundary"="protected_area"]({b});'
                 'way["leisure"="nature_reserve"]({b});relation["leisure"="nature_reserve"]({b}););',
}


# The course keeps a copy of the OpenStreetMap lines of every class country. It loads in seconds, the public servers need minutes.
COURSE_MAPS = os.environ.get("ATLAS_COURSE_MAPS", "https://raw.githubusercontent.com/saeed491/mec526-renewable-energy/main/course_maps")


def _course_copy(iso, name, out, tries=4):
    """Load the course copy of one map file. Returns its date, or None if there is no copy for this country."""
    for i in range(tries):
        try:
            if COURSE_MAPS.startswith("http"):
                base = COURSE_MAPS if i % 2 == 0 else COURSE_MAPS.replace("raw.githubusercontent.com/saeed491/mec526-renewable-energy/main", "cdn.jsdelivr.net/gh/saeed491/mec526-renewable-energy@main")
                day, body = (requests.get(f"{base}/{iso}/{f}", headers=UA, timeout=60) for f in ("date.txt", name + ".gz"))
                if 404 in (day.status_code, body.status_code):
                    return None                          # no copy for this country
                day.raise_for_status(); body.raise_for_status()
                day, body = day.text, body.content
            else:
                folder = Path(COURSE_MAPS) / iso
                if not (folder / "date.txt").exists():
                    return None
                day, body = (folder / "date.txt").read_text(), (folder / (name + ".gz")).read_bytes()
            text = gzip.decompress(body)
            break
        except (requests.RequestException, OSError, EOFError):
            if i == tries - 1:
                return None
            time.sleep(3 * (i + 1))                      # a short network problem: try again before we ask the slow public servers
    tmp = Path(str(out) + ".part")
    tmp.write_bytes(text)
    tmp.replace(out)
    return day.strip()


_BEST = [0]                                              # the server that answered last is asked first


def _overpass(query, note):
    """Ask the public map servers. They are often busy, so we try several times."""
    err = None
    for i in range(4 * len(OVERPASS)):
        k = (_BEST[0] + i) % len(OVERPASS)
        try:
            r = requests.post(OVERPASS[k], data={"data": f"[out:json][timeout:90];{query}out geom;"}, headers=UA, timeout=(15, 110))
            r.raise_for_status()
            js = r.json()
            if "remark" not in js:                       # a remark means that the answer is not complete
                _BEST[0] = k
                return js["elements"]
            err = js["remark"]
        except (requests.RequestException, ValueError) as x:
            err = str(x)
        wait = min(4 * (i + 1), 30)
        print(f"  {note}: map server busy, next try in {wait} s", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"servers busy ({str(err)[:90]})")


def osm(kind, bbox, data, results, step=2.0, course_copy=True):
    """Power lines, main roads, pipelines or protected areas from OpenStreetMap.

    First the course copy of the country. If there is none, or with course_copy=False, the public servers,
    in squares of step x step degrees.
    """
    import json
    from shapely.geometry import LineString
    from shapely.ops import linemerge, polygonize, unary_union
    p, day = Path(data) / f"osm_{kind}.geojson", None
    if not p.exists() and course_copy:
        day = _course_copy(Path(data).name, p.name, p)
        if day:
            print(f"  {kind}: course copy of OpenStreetMap, {day}", flush=True)
    if not p.exists():
        w, s, e, n = bbox
        parts = Path(data) / "osm_parts"
        parts.mkdir(parents=True, exist_ok=True)
        nx, ny = max(1, math.ceil((e - w) / step)), max(1, math.ceil((n - s) / step))
        seen = {}
        for i in range(nx * ny):
            c, r = i % nx, i // nx
            b = f"{s + r * (n - s) / ny:.4f},{w + c * (e - w) / nx:.4f},{s + (r + 1) * (n - s) / ny:.4f},{w + (c + 1) * (e - w) / nx:.4f}"
            q = parts / f"{kind}_{b.replace(',', '_')}.json"
            if not q.exists():
                try:
                    els = _overpass(QUERIES[kind].format(b=b), f"{kind} {i + 1}/{nx * ny}")
                except RuntimeError as err:
                    raise RuntimeError(
                        f"The OpenStreetMap download is not finished: {err}. Run this cell again, it continues where it stopped. "
                        f"Or put {p.name} from the class data pack in {p.parent}.") from None
                q.write_text(json.dumps(els))
            for el in json.loads(q.read_text()):
                seen[(el["type"], el.get("id", len(seen)))] = el
        geo, carries = [], []
        for el in seen.values():
            ways = [el] if el["type"] == "way" else [m for m in el.get("members", []) if m.get("role") != "inner"]
            lines = [LineString([(c["lon"], c["lat"]) for c in x["geometry"] if c]) for x in ways
                     if len([c for c in x.get("geometry") or [] if c]) > 1]
            if kind != "protected":
                geo += lines
                carries += [el.get("tags", {}).get("substance", "not given")] * len(lines)
            elif lines:
                m = unary_union(lines)
                geo += list(polygonize(linemerge(m) if m.geom_type == "MultiLineString" else m))
        extra = {"substance": carries} if kind == "pipelines" else {}
        gpd.GeoDataFrame(extra, geometry=geo, crs="EPSG:4326").to_file(p, driver="GeoJSON")
    log_source(results, "osm", p.name, day)
    return gpd.read_file(p)


def rivers(iso3, border, data, results):
    """HydroRIVERS lines inside the country. DIS_AV_CMS is the mean flow in m3/s (model, 1971 to 2000), LENGTH_KM the length."""
    import tempfile
    p = Path(data) / "rivers.gpkg"
    if not p.exists():
        part = "af" if iso3 in ("TUN", "MAR", "EGY", "LBY", "DZA") else "eu"                   # regions of HydroRIVERS: Africa, Europe and Middle East
        z = Path(tempfile.gettempdir()) / f"HydroRIVERS_{part}.zip"
        fetch(f"https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_{part}_shp.zip", z)
        g = gpd.read_file(f"zip://{z}!HydroRIVERS_v10_{part}_shp/HydroRIVERS_v10_{part}.shp", bbox=tuple(border.total_bounds))
        g = g[g.intersects(border.union_all())]
        g[["HYRIV_ID", "NEXT_DOWN", "LENGTH_KM", "UPLAND_SKM", "DIS_AV_CMS", "geometry"]].to_file(p, driver="GPKG")
    log_source(results, "rivers", p.name)
    return gpd.read_file(p)


def river_flow(lat, lon, mean=None, start="2008-01-01", end="2022-07-31", results=None, data=None):
    """Daily flow (m3/s) of the GloFAS model near a point. Returns (Series, lat, lon of the model cell).

    The cells are 5 km wide and can miss the river. With mean (the flow of HydroRIVERS) we look at the 9 cells
    around the point for one year, and take the one with the nearest mean flow. The free service allows about
    600 small questions a minute, so we ask only what we need and keep the answer (data: your data folder).
    """
    import numpy as np
    import pandas as pd
    keep = Path(data) / f"flow_{lat:.3f}_{lon:.3f}.csv" if data else None
    if keep and keep.exists():
        t = pd.read_csv(keep, index_col=0, parse_dates=True)
        la, lo = (float(x) for x in t.columns[0].split("_"))
        return t.iloc[:, 0], la, lo

    def ask(pts, a, b):
        par = dict(latitude=",".join(f"{x:.4f}" for x, _ in pts), longitude=",".join(f"{y:.4f}" for _, y in pts), daily="river_discharge", start_date=a, end_date=b, cell_selection="nearest")
        err = None
        for i in range(4):
            try:
                r = requests.get("https://flood-api.open-meteo.com/v1/flood", params=par, headers=UA, timeout=120)
                if r.status_code == 429:
                    print("  river flow: the free service asks us to wait one minute", flush=True); time.sleep(61); err = "limit of the free service"
                    continue
                r.raise_for_status()
                js = r.json()
                return js if isinstance(js, list) else [js]
            except (requests.RequestException, ValueError) as x:
                err = x; time.sleep(3 * (i + 1))
        raise RuntimeError(f"The river flow service did not answer ({str(err)[:90]}). Run this cell again later.")

    series = lambda q: pd.Series(q["daily"]["river_discharge"], index=pd.to_datetime(q["daily"]["time"]), dtype=float).dropna()
    if mean:
        near = [(abs(np.log(series(q).mean() / mean)), q["latitude"], q["longitude"]) for q in ask([(lat + i * .05, lon + j * .05) for i in (0, -1, 1) for j in (0, -1, 1)], "2015-01-01", "2015-12-31") if series(q).mean() > 0]
        if not near:
            raise RuntimeError("The model has no river here. Take a point on a larger river.")
        _, lat, lon = min(near)
    q = ask([(lat, lon)], start, end)[0]
    s = series(q)
    if len(s) < 700 or s.mean() <= 0:
        raise RuntimeError("The model has no river here. Take a point on a larger river.")
    if keep:
        s.to_frame(f"{q['latitude']}_{q['longitude']}").to_csv(keep)
    if results:
        log_source(results, "river_flow", f"{q['latitude']:.3f}, {q['longitude']:.3f}")
    return s, q["latitude"], q["longitude"]
