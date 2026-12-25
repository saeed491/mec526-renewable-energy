"""Helper code for the solar tower (notebooks 02 and 03).

MEC 526 Renewable Energy. Dr. Muhammad Saeed, saeed.aarib@gmail.com
Simple models for a first design. They are not a replacement for ray tracing or a detailed cycle code.
"""
import functools
import json

import numpy as np

from . import download as dl


# ---------------------------------------------------------------- hourly sunlight and temperature
def hourly(lat, lon, data, results, year=2023):
    """DNI in W/m2, air temperature in C, for each hour of one year (NASA POWER, middle of the hour, UTC)."""
    f = data / f"nasa_{lat:.2f}_{lon:.2f}_{year}.json"
    url = ("https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=ALLSKY_SFC_SW_DNI,T2M&community=RE"
           f"&longitude={lon:.4f}&latitude={lat:.4f}&start={year}0101&end={year}1231&format=JSON&time-standard=UTC")
    dl.fetch(url, f)
    p = json.load(open(f))["properties"]["parameter"]
    k = sorted(p["ALLSKY_SFC_SW_DNI"])
    dni = np.array([p["ALLSKY_SFC_SW_DNI"][i] for i in k], float)
    t = np.array([p["T2M"][i] for i in k], float)
    dl.log_source(results, "nasa_power", f.name)
    return np.where(dni < 0, 0, dni)[:8760], np.where(t < -90, np.nan, t)[:8760]


def sun_vector(lat, lon, hour_of_year):
    """unit vector to the Sun (east, north, up). hour_of_year in UTC, middle of the hour = 0.5, 1.5, ..."""
    h = np.asarray(hour_of_year, float)
    b = 2 * np.pi * (h / 24) / 365
    dec = 0.006918 - 0.399912 * np.cos(b) + 0.070257 * np.sin(b) - 0.006758 * np.cos(2 * b) + 0.000907 * np.sin(2 * b)
    eot = 229.18 * (0.000075 + 0.001868 * np.cos(b) - 0.032077 * np.sin(b) - 0.014615 * np.cos(2 * b) - 0.040849 * np.sin(2 * b))
    w = np.radians(15 * (h % 24 + lon / 15 + eot / 60 - 12))
    f = np.radians(lat)
    return np.stack([-np.cos(dec) * np.sin(w), np.cos(f) * np.sin(dec) - np.sin(f) * np.cos(dec) * np.cos(w),
                     np.sin(f) * np.sin(dec) + np.cos(f) * np.cos(dec) * np.cos(w)], -1)


# ---------------------------------------------------------------- mirror field
def places(tower_m, mirror_m2, r_min=0.75, r_max=7.0):
    """Possible places for heliostats in rings around the tower: x (east), y (north) in m.
    Near the tower half of the land is covered with mirrors, far away only 15 %, so that mirrors do not hide each other."""
    x, y, r, k = [], [], r_min * tower_m, 0
    size = np.sqrt(mirror_m2)
    while r < r_max * tower_m:
        cover = max(0.15, 0.55 - 0.08 * r / tower_m)
        dr = size * 1.45 * (0.5 / cover) ** 0.6
        n = max(6, int(2 * np.pi * r * dr * cover / mirror_m2))
        a = 2 * np.pi * (np.arange(n) + 0.5 * (k % 2)) / n
        x.append(r * np.sin(a)); y.append(r * np.cos(a))
        r += dr; k += 1
    return np.concatenate(x), np.concatenate(y)


def attenuation(d):
    """share of the light that is left after d metres of clear air"""
    d = np.asarray(d, float)
    return np.where(d <= 1000, 0.99321 - 1.176e-4 * d + 1.97e-8 * d ** 2, np.exp(-1.106e-4 * d))


# ---------------------------------------------------------------- molten salt, 60 % NaNO3 + 40 % KNO3, T in C
def salt_density(T):
    return 2090 - 0.636 * T


def salt_cp(T):
    return 1443 + 0.172 * T


# ---------------------------------------------------------------- CO2
@functools.lru_cache(maxsize=256)
def _curve(p):
    """table of T and h of CO2 at one pressure, so that the heat exchanger is fast"""
    from CoolProp.CoolProp import PropsSI
    T = np.concatenate([np.linspace(285, 420, 900), np.linspace(420.5, 1150, 700)])
    return T, PropsSI("H", "T", T, "P", np.full(T.size, p), "CO2")


def recuperator(h_hot, p_hot, m_hot, h_cold, p_cold, m_cold, pinch=10, n=40):
    """Largest heat flow with at least `pinch` K between the two streams at every place.
    h in J/kg at the inlets, p in Pa, m in kg/s. Returns Q in W, h_hot_out, h_cold_out."""
    Th, hh = _curve(round(float(p_hot))); Tc, hc = _curve(round(float(p_cold)))
    T_h, T_c = (lambda h: np.interp(h, hh, Th)), (lambda h: np.interp(h, hc, Tc))
    x = np.linspace(0, 1, n)                                    # 0 = cold end, 1 = hot end
    gap = lambda q: (T_h(h_hot - q * (1 - x) / m_hot) - T_c(h_cold + q * x / m_cold)).min()
    if T_h(h_hot) - T_c(h_cold) <= pinch:
        return 0.0, h_hot, h_cold
    lo, hi = 0.0, min(m_hot * (h_hot - np.interp(T_c(h_cold) + pinch, Th, hh)), m_cold * (np.interp(T_h(h_hot) - pinch, Tc, hc) - h_cold))
    if gap(hi) >= pinch - 1e-6:
        lo = hi
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) >= pinch else (lo, mid)
    return float(lo), h_hot - lo / m_hot, h_cold + lo / m_cold


def size(h_hot, p_hot, m_hot, h_cold, p_cold, m_cold, q, n=60):
    """UA in W/K of a counter flow heat exchanger that moves q (W). It is cut in n pieces, because cp of CO2 changes a lot.
    h in J/kg at the two inlets, p in Pa, m in kg/s. A large UA means a large and expensive heat exchanger."""
    if q <= 0:
        return 0.0
    x = np.linspace(0, 1, n + 1)
    Th, hh = _curve(round(float(p_hot))); Tc, hc = _curve(round(float(p_cold)))
    d = np.maximum(np.interp(h_hot - q * (1 - x) / m_hot, hh, Th) - np.interp(h_cold + q * x / m_cold, hc, Tc), 0.1)
    a, b = d[:-1], d[1:]
    same = np.abs(a - b) < 1e-6
    lm = np.where(same, a, (a - b) / np.log(np.where(same, 2, a / b)))
    return float((q / n / lm).sum())
