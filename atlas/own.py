"""Helpers for notebooks 08 (geothermal and biomass) and 09 (batteries and hydrogen). MEC 526, Dr. Muhammad Saeed, saeed.aarib@gmail.com
First design with simple models. Not validated for a real project.

Sources
 [1] Global Heat Flow Database, release 2024, version 2026.03, CC BY 4.0. doi.org/10.5880/fidgeo.2024.014
 [2] GEOPHIRES-X (MIT licence), github.com/NREL/GEOPHIRES-X: cost of a well (curves of 2025), ORC plant, exergy of hot water.
 [3] FAO, crop production, through Our World in Data (CC BY 4.0).
 [4] Residue factors: IPCC 2019 and Scarlat and others 2010, values as collected in arxiv.org/abs/2508.12457.
 [5] NASA POWER, hourly sunlight, temperature and wind at 50 m.
 [6] IEA (2026), Global Hydrogen Review 2026, assumptions annex (CC BY 4.0): electrolyser.
"""
import gzip
import io
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from . import csp
from . import download as dl


# ------------------------------------------------------------------ data
def _region(name, data, results, key):
    """One file of the class region (longitude 3 to 64, latitude 14 to 48) from the course copy on GitHub."""
    p = Path(data) / name
    day = None
    if not p.exists():
        day = dl._course_copy("region", name, p)
        if day is None:
            raise RuntimeError(f"The course file {name} did not load. Run this cell again in one minute.")
    dl.log_source(results, key, name, day)
    return p


def heat_flow(border, data, results, around_km=300):
    """Measured heat flow q (mW/m2) in the country and around it. Values below 10 and above 250 are left out: too local for a map."""
    d = pd.read_csv(_region("heatflow.csv", data, results, "heatflow"))
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=4326)
    shape = border.to_crs(4326).union_all()
    a, b, c, e = shape.bounds
    m = around_km / 95
    g = g[g.lon.between(a - m, c + m) & g.lat.between(b - m, e + m) & g.q.between(10, 250)]
    crs = border.estimate_utm_crs()
    g = g.to_crs(crs)
    land = border.to_crs(crs).union_all()
    g["km"] = g.distance(land) / 1000
    g["inside"] = g.km == 0
    return g[g.km <= around_km].reset_index(drop=True)


def hot_springs(data, results):
    """Hot springs in and near the country (OpenStreetMap)."""
    iso = Path(data).name
    p = Path(data) / "osm_hot_springs.geojson"
    day = None
    if not p.exists():
        day = dl._course_copy(iso, p.name, p)
        if day is None:
            raise RuntimeError("The course file with the hot springs did not load. Run this cell again in one minute.")
    dl.log_source(results, "hot_springs", p.name, day)
    return gpd.read_file(p)


def crops(iso, data, results, years=5):
    """Mean harvest of the last years in t a year: wheat, barley, maize, rice."""
    d = pd.read_csv(_region("crops.csv", data, results, "crops"))
    d = d[(d.code == iso)]
    d = d[d.year > d.year.max() - years]
    return d.groupby("crop").tonnes.mean()


def coast(data, results):
    """Coast line, Natural Earth 1 : 10 million (public domain)."""
    return gpd.read_file(_region("coast.geojson", data, results, "coast"))


# ------------------------------------------------------------------ from points to a map
def coarse(grid, step=10):
    """x, y (m) of the middle of blocks of step x step cells, and a function that brings block values back to the grid"""
    h, w = int(np.ceil(grid.height / step)), int(np.ceil(grid.width / step))
    X, Y = np.meshgrid((np.arange(w) + .5) * step, (np.arange(h) + .5) * step)
    x, y = grid.transform.c + X * grid.transform.a, grid.transform.f + Y * grid.transform.e

    def back(a):
        from scipy.ndimage import map_coordinates
        r, c = np.meshgrid((np.arange(grid.height) + .5) / step - .5, (np.arange(grid.width) + .5) / step - .5, indexing="ij")
        return map_coordinates(np.asarray(a, float), [r, c], order=1, mode="nearest")
    return x, y, back


# ------------------------------------------------------------------ geothermal
def exergy(T, T0):
    """largest possible work of hot water, kJ/kg, constant heat capacity 4.19 kJ/(kg K). T and T0 in C"""
    a, b = np.asarray(T, float) + 273.15, np.asarray(T0, float) + 273.15
    return 4.19 * (a - b - b * np.log(a / b))


def orc_share(T):
    """share of the exergy that a simple organic Rankine plant makes into electricity, air at 25 C [2]. Good for 100 to 200 C"""
    return np.clip(2.676e-3 * np.asarray(T, float) - 0.1012, 0, 0.45)


def well_cost(depth_m):
    """one large vertical well, million USD, curve of 2025 for the USA [2]"""
    d = np.asarray(depth_m, float)
    return (0.248458 * d ** 2 + 935.8985 * d + 626586.68) / 1e6


def orc_cost(T, MW):
    """ORC plant, USD/kW [2]"""
    T = np.asarray(T, float)
    c = np.where(T < 150, -1.458333e-3 * T ** 3 + 7.6875e-1 * T ** 2 - 1.347917e2 * T + 1.0075e4, 2231 - 2 * (T - 150))
    return c * (np.maximum(MW, .1) / 15) ** -0.06


# ------------------------------------------------------------------ biomass
RESIDUE = pd.DataFrame({"straw_per_grain": [1.3, 1.3, 1.0, 1.4], "may_take": [0.40, 0.40, 0.50, 0.60], "GJ_t": [17.2, 17.2, 17.3, 14.6]},
                       index=["wheat", "barley", "maize", "rice"])          # [4]; barley: values of wheat


def collect(tonnes, grid, radius_km):
    """tonnes a year within radius_km of every cell, and tonne-kilometres (straight line) to bring them there"""
    from scipy.signal import fftconvolve
    n = int(radius_km * 1000 / grid.cell_m)
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    d = np.hypot(x, y) * grid.cell_m / 1000
    k = (d <= radius_km).astype(float)
    a = np.nan_to_num(np.asarray(tonnes, float))
    return np.maximum(fftconvolve(a, k, mode="same"), 0), np.maximum(fftconvolve(a, k * d, mode="same"), 0)


# ------------------------------------------------------------------ one year, hour by hour
def hourly(lat, lon, data, results, year=2023):
    """table with the hours of one year in UTC: ghi, dni (W/m2), temp (C), wind50 (m/s). NASA POWER [5]"""
    p = Path(data) / f"hourly_{lat:.2f}_{lon:.2f}_{year}.json"
    if not p.exists():
        raw = Path(str(p) + ".raw")
        dl.fetch("https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,T2M,WS50M&community=RE"
                 f"&longitude={lon:.4f}&latitude={lat:.4f}&start={year}0101&end={year}1231&format=JSON&time-standard=UTC", raw)
        q = json.load(open(raw))["properties"]["parameter"]
        json.dump({k: [v[i] for i in sorted(v)] for k, v in q.items()}, open(p, "w"))
        raw.unlink()
    q = json.load(open(p))
    dl.log_source(results, "nasa_power", p.name)
    t = pd.DataFrame({"ghi": q["ALLSKY_SFC_SW_DWN"], "dni": q["ALLSKY_SFC_SW_DNI"], "temp": q["T2M"], "wind50": q["WS50M"]}, dtype=float)[:8760]
    return t.where(t > -90).interpolate(limit_direction="both").clip(lower={"ghi": 0, "dni": 0, "temp": -60, "wind50": 0}, axis=1)


def pv_hours(t, lat, lon, year_kWh=None, tracker=False):
    """electricity of 1 kW of panels in each hour, kW. Fixed panel (tilt = latitude, to the equator) or one-axis tracker (north-south).
    If year_kWh is given, the year is scaled to this value (PVOUT of the Global Solar Atlas)."""
    s = csp.sun_vector(lat, lon, np.arange(8760) + .5)
    up = np.maximum(s[:, 2], 0)
    dhi = np.maximum(t.ghi.to_numpy() - t.dni.to_numpy() * up, 0)
    if tracker:
        r = np.clip(np.degrees(np.arctan2(s[:, 0], np.maximum(s[:, 2], 1e-3))), -55, 55)
        nz = np.cos(np.radians(r)); cosi = np.maximum(s[:, 0] * np.sin(np.radians(r)) + s[:, 2] * nz, 0)
    else:
        b = np.radians(min(abs(lat), 35)); nz = np.cos(b); cosi = np.maximum(-np.sign(lat) * s[:, 1] * np.sin(b) + s[:, 2] * nz, 0)
    g = np.where(up > 0, t.dni * cosi, 0) + dhi * (1 + nz) / 2 + 0.25 * t.ghi * (1 - nz) / 2
    p = g / 1000 * (1 - 0.0035 * (t.temp + g * 0.028 - 25)) * 0.86
    p = np.clip(p.to_numpy(), 0, None)
    if year_kWh:
        p = p * year_kWh / p.sum()
    return p


def wind_hours(t, mean_speed, cf):
    """electricity of 1 kW of wind turbines in each hour, kW: the hours of NASA, the mean speed and the capacity factor of the Global Wind Atlas"""
    v = t.wind50.to_numpy() * mean_speed / t.wind50.mean()
    lo, hi = 0.5, 2.0
    curve = lambda k: np.where((v * k >= 3) & (v * k < 25), np.clip(((v * k) ** 3 - 27) / (11.5 ** 3 - 27), 0, 1), 0)
    for _ in range(40):                                      # find the factor that gives the capacity factor of the map
        k = (lo + hi) / 2
        lo, hi = (k, hi) if curve(k).mean() < cf else (lo, k)
    return curve(k)


def run_battery(gen, load, store_kWh, eff=0.88, start=0.5):
    """Many designs at the same time. gen: hours x designs (kW), load: kW (one number), store_kWh: one value for each design.
    Gives the served energy (hours x designs) and the energy that is cut (kWh a year)."""
    gen = np.asarray(gen, float); gen = gen[:, None] if gen.ndim == 1 else gen
    E = np.broadcast_to(np.asarray(store_kWh, float), gen.shape[1:]).copy()
    e, a, out, cut = E * start, eff ** 0.5, np.empty_like(gen), np.zeros(gen.shape[1])
    for h in range(len(gen)):
        d = gen[h] - load
        up = np.minimum(np.maximum(d, 0), (E - e) / a)
        down = np.minimum(np.maximum(-d, 0), e * a)
        e = e + up * a - down / a
        out[h] = np.minimum(gen[h], load) + down
        cut += np.maximum(d, 0) - up
    return out, cut


def excluded_of(results, layer, grid):
    """land that the student has excluded in an older layer (True = not possible), or None"""
    import rasterio
    p = Path(results) / layer / "score.tif"
    if not p.exists():
        return None
    a = rasterio.open(p).read(1)
    return (a == 254) if a.shape == (grid.height, grid.width) else None


def sunniest(pv, grid, block=20):
    """longitude and latitude of the block of land with the highest mean value"""
    from rasterio.warp import transform
    from scipy.ndimage import uniform_filter
    good = np.isfinite(pv) & grid.inside
    m = uniform_filter(np.where(good, pv, 0.0), block) / np.maximum(uniform_filter(good.astype(float), block), 1e-6)
    m[uniform_filter(good.astype(float), block) < 0.9] = -1
    r, c = np.unravel_index(m.argmax(), m.shape)
    x, y = grid.transform * (c + .5, r + .5)
    lon, lat = transform(grid.crs, "EPSG:4326", [x], [y])
    return round(lon[0], 4), round(lat[0], 4)
