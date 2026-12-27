"""Helpers for notebooks 06 (water map) and 07 (water turbine). MEC 526, Dr. Muhammad Saeed, saeed.aarib@gmail.com
First design with simple models. Not validated for a real project.

Sources
 [1] ESHA, Guide on How to Develop a Small Hydropower Plant (2004), part 2, chapter 6: range of heads.
 [2] RETScreen Engineering and Cases Textbook, small hydro chapter, appendix A: efficiency of turbines.
 [3] O'Connor and others (2015), Hydropower Baseline Cost Modeling, Version 2, ORNL/TM-2015/471 (USA, USD of 2014).
 [4] IRENA (2026), Renewable power generation costs in 2025: level of the world.
 [5] Real turbines of ANDRITZ and Voith: water_library.json, with a link for each one.
 [6] Ogayar and Vidal (2009), Renewable Energy 34, 6-13: price of the machines by type.
"""
import json
import math
from pathlib import Path

import numpy as np

G, RHO = 9.81, 1000.0
FT = 0.3048
EX = np.linspace(0, 100, 101)                          # share of the year in %, for flow duration curves

TYPES = {  # heads [1], smallest flow as share of the design flow (teaching values), runaway speed / speed [1]
    "kaplan":    dict(name="Kaplan, blades move", H=(2, 40), qmin=0.15, run=3.2, group="reaction", line="low head, flow changes a lot"),
    "propeller": dict(name="Propeller, blades fixed", H=(2, 40), qmin=0.65, run=2.6, group="reaction", line="low head, steady flow"),
    "francis":   dict(name="Francis", H=(25, 350), qmin=0.35, run=2.2, group="reaction", line="medium head"),
    "pelton":    dict(name="Pelton", H=(50, 1300), qmin=0.10, run=1.9, group="impulse", line="high head, small flow"),
    "turgo":     dict(name="Turgo", H=(50, 250), qmin=0.10, run=1.9, group="impulse", line="between Pelton and Francis, small plants"),
    "crossflow": dict(name="Crossflow (Banki)", H=(5, 200), qmin=0.15, run=1.8, group="impulse", line="small plants, simple and cheap")}


def fdc_shape(mean, cv, low=0.0):
    """Teaching curve: log-normal with mean and variation (cv = standard deviation / mean), plus a steady part low (share of the mean)."""
    from statistics import NormalDist
    m = 1 - low
    s2 = math.log(1 + (cv / m) ** 2); s = math.sqrt(s2)
    p = np.clip(1 - EX / 100, 0.004, 0.996)
    z = np.array([NormalDist().inv_cdf(float(x)) for x in p])
    q = np.exp(s * z - s2 / 2)
    q *= m / np.trapezoid(q, EX / 100)
    return mean * (low + q)


def friction(Re, rel):
    """Darcy friction factor, Swamee and Jain"""
    return 0.25 / math.log10(rel / 3.7 + 5.74 / Re ** 0.9) ** 2 if Re > 4000 else 64 / max(Re, 1)


def synchronous(rpm, f=50):
    """speed of a generator without gearbox, 60 f / pole pairs: the highest one that is not more than 10 % above rpm"""
    pp = max(2, math.ceil(60 * f / (1.10 * rpm) - 1e-9))
    return 60 * f / pp, 2 * pp


# ------------------------------------------------------------------ efficiency [2]
def efficiency(kind, Q, Qd, H, jets=1, D=None, Rm=4.5):
    """efficiency of the turbine at the flow Q (array) when it is designed for Qd"""
    Q = np.asarray(Q, float); x = np.maximum(Q, 0)
    d = (0.41 if Qd ** 0.473 * 0.46 >= 1.8 else 0.46) * Qd ** 0.473
    if kind == "francis":
        nq = 600 * H ** -0.5; a = ((nq - 56) / 256) ** 2; b = (0.081 + a) * (1 - 0.789 * d ** -0.2)
        ep = 0.919 - a + b - 0.0305 + 0.005 * Rm; Qp = 0.65 * Qd * nq ** 0.05; k = max(3.94 - 0.0195 * nq, 0.5)
        low = (1 - 1.25 * np.maximum((Qp - x) / Qp, 0) ** k) * ep
        er = (1 - 0.0072 * nq ** 0.4) * ep
        e = np.where(x <= Qp, low, ep - ((x - Qp) / max(Qd - Qp, 1e-9)) ** 2 * (ep - er))
    elif kind in ("kaplan", "propeller"):
        nq = 800 * H ** -0.5; a = ((nq - 170) / 700) ** 2; b = (0.095 + a) * (1 - 0.789 * d ** -0.2)
        ep = 0.905 - a + b - 0.0305 + 0.005 * Rm
        e = (1 - 3.5 * np.abs((0.75 * Qd - x) / (0.75 * Qd)) ** 6) * ep if kind == "kaplan" else (1 - 1.25 * np.maximum((Qd - x) / Qd, 0) ** 1.13) * ep
    elif kind in ("pelton", "turgo"):
        ep = 0.864 * (D or 1.0) ** 0.04; Qp = (0.662 + 0.001 * jets) * Qd
        e = (1 - (1.31 + 0.025 * jets) * np.abs((Qp - x) / Qp) ** (5.6 + 0.4 * jets)) * ep - (0.03 if kind == "turgo" else 0)
    else:
        r = np.maximum((Qd - x) / Qd, 0); e = 0.79 - 0.15 * r - 1.37 * r ** 14
    return np.clip(np.where(x < TYPES[kind]["qmin"] * Qd * 0.999, 0, e), 0, 0.96)


# ------------------------------------------------------------------ cost [3], level [4]
def capex(P_kW, H, level=0.52):
    """USD for the whole plant with a new weir and waterway. Model of [3] for 3 MW and more. Below 3 MW the exponent of the canal plants of [3] is used."""
    P = P_kW / 1000; h = max(H, 1) / FT
    big = lambda p: 9_605_710 * p ** 0.977 * h ** -0.126
    return level * (big(P) if P >= 3 else big(3.0) * (P / 3) ** 0.810)


def capex_storage(P_kW, level=0.52, lakes_exist=False):
    """USD for a pumped storage plant [3], 40 to 1 150 MW"""
    P = P_kW / 1000
    return level * (3_008_246 * P * math.exp(-0.000460 * P) if lakes_exist else 4_882_655 * P * math.exp(-0.000776 * P))


MACHINE = {  # turbine, generator and control of one unit, USD of 2009: a x P(kW)^b x H^c. Ogayar and Vidal (2009), made for units below 2 MW [6]
    "kaplan": (46198.0, 0.41662, -0.113901), "propeller": (27102.0, 0.41662, -0.113901), "francis": (35720.0, 0.439865, -0.127243), "pelton": (24593.0, 0.6355275, -0.281735),
    "turgo": (24593.0, 0.6355275, -0.281735), "crossflow": (35720.0, 0.439865, -0.127243)}          # propeller: value of the semi-Kaplan. Turgo like Pelton and crossflow like Francis, because no good data were found


def machine_usd(kind, P_kW, H):
    a, b, c = MACHINE[kind]
    return a * max(P_kW, 1) ** b * H ** c


def library():
    """Real turbines: list of dict(name, kind, P (MW), H (m), rpm, D (runner, m), Q (m3/s), source)."""
    return json.loads((Path(__file__).parent / "water_library.json").read_text(encoding="utf-8"))["turbines"]


# ------------------------------------------------------------------ maps
def reach_ends(rivers, dem_files, grid, fine=5):
    """Height of the two ends of every river piece, m. The lowest of 3 x 3 small cells is taken: this is the bottom of the valley."""
    from scipy.ndimage import minimum_filter

    from . import grid as gr
    g = gr.Grid(grid.crs, grid.transform * grid.transform.scale(1 / fine), grid.height * fine, grid.width * fine, grid.cell_m / fine, None)
    z = gr.to_grid(dem_files, g, how="bilinear")
    low = minimum_filter(np.where(np.isnan(z), 9e9, z), size=3)
    low[low > 8e9] = np.nan
    out = np.full((len(rivers), 2), np.nan)
    inv = ~g.transform
    for i, line in enumerate(rivers.to_crs(grid.crs).geometry):
        parts = list(line.geoms) if line.geom_type == "MultiLineString" else [line]
        for j, (x, y) in enumerate((parts[0].coords[0][:2], parts[-1].coords[-1][:2])):
            c, r = inv * (x, y)
            if 0 <= int(r) < g.height and 0 <= int(c) < g.width:
                out[i, j] = low[int(r), int(c)]
    return out


def reach_map(rivers, value, grid, buffer_m=750):
    """Value of every river piece on the grid. Where two pieces meet, the higher value wins. NaN away from the rivers."""
    from rasterio.features import rasterize
    ok = np.isfinite(value)
    order = np.argsort(np.where(ok, value, -1))
    shapes = rivers.to_crs(grid.crs).geometry.buffer(buffer_m)
    pairs = [(shapes.iloc[i], float(value[i])) for i in order if ok[i]]
    if not pairs:
        return np.full((grid.height, grid.width), np.nan, "float32")
    return rasterize(pairs, (grid.height, grid.width), transform=grid.transform, fill=np.nan, dtype="float32")


def at_points(a, points, grid):
    """value of the map a at each point (GeoSeries)"""
    inv = ~grid.transform
    v = []
    for p in points.to_crs(grid.crs):
        c, r = inv * (p.x, p.y)
        v.append(a[int(r), int(c)] if 0 <= int(r) < grid.height and 0 <= int(c) < grid.width else np.nan)
    return np.array(v, float)


def best_reaches(rivers, score, grid, columns, n=5, apart_km=20):
    """The n best river pieces, at least apart_km from each other, in the form of sites.geojson."""
    mid = rivers.to_crs(grid.crs).geometry.interpolate(0.5, normalized=True)
    ll = mid.to_crs("EPSG:4326")
    out, used = [], []
    for i in np.argsort(-np.where(np.isfinite(score), score, -1)):
        if not score[i] > 0 or len(out) == n:
            break
        p = mid.iloc[i]
        if any(math.hypot(p.x - a, p.y - b) < apart_km * 1000 for a, b in used):
            continue
        used.append((p.x, p.y))
        q = {"rank": len(out) + 1, "score": round(float(score[i]), 1), **{k: round(float(v[i]), 2) for k, v in columns.items()}}
        out.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(ll.iloc[i].x, 5), round(ll.iloc[i].y, 5)]}, "properties": q})
    return out


def highest_near(z, ok, grid, radius_km=3.0):
    """Highest allowed place within radius_km of every cell, m. -inf if there is none."""
    from scipy.ndimage import maximum_filter
    k = int(radius_km * 1000 / grid.cell_m)
    y, x = np.ogrid[-k:k + 1, -k:k + 1]
    return maximum_filter(np.where(ok & np.isfinite(z), z, -np.inf), footprint=x ** 2 + y ** 2 <= k ** 2)
