"""Helpers for notebook 05 (wind turbine). MEC 526, Dr. Muhammad Saeed, saeed.aarib@gmail.com
First design with simple models. Not validated for a real project.

Sources
 [1] Rotor efficiency: Wilson, Lissaman, Walker (1976), fit used in Manwell, McGowan, Rogers, Wind Energy Explained.
 [2] Cost levels: NREL, Cost of Wind Energy Review: 2024 Edition, docs.nlr.gov/docs/fy25osti/91775.pdf (values of 2023, USA).
 [3] How cost grows with size: Fingersh, Hand, Laxson (2006), NREL/TP-500-40566.
 [4] Power curves in wind_library.json: NREL turbine-models, github.com/NREL/turbine-models (BSD 3-Clause, licence text in that file).
"""
import json
import math
from pathlib import Path

import numpy as np

BETZ = 16 / 27
ROTORS = {"three": dict(name="Horizontal axis, 3 blades", B=3, lam=8.0, vert=False),
          "two": dict(name="Horizontal axis, 2 blades", B=2, lam=9.0, vert=False),
          "darrieus": dict(name="Vertical axis, Darrieus (lift)", cp=0.40, lam=4.0, vert=True),
          "savonius": dict(name="Vertical axis, Savonius (drag)", cp=0.18, lam=0.9, vert=True)}


# one real blade does not stay good at every tip speed ratio: values from bem() below for the blade of blade()
_L = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
_CP = {"three": [0, 0, 0.019, 0.092, 0.223, 0.370, 0.462, 0.494, 0.501, 0.480, 0.443, 0.397, 0.340, 0.271, 0.189, 0.09],
       "two": [0, 0, 0.011, 0.058, 0.147, 0.260, 0.367, 0.437, 0.472, 0.486, 0.479, 0.449, 0.410, 0.363, 0.306, 0.24]}


def cp_best(lam, B=3, LD=100):
    """Upper line [1]: the best rotor that can be built for each tip speed ratio, with B blades and lift/drag LD."""
    L = np.maximum(np.asarray(lam, float), 1.0)
    c = BETZ * L / (L + (1.32 + ((L - 8) / 20) ** 2) / B ** (2 / 3)) - 0.57 * L ** 2 / (LD * (L + 1 / (2 * B)))
    return np.clip(c, 0, BETZ)


def cp_rotor(lam, kind="three"):
    """Share of the wind power that one rotor takes at the tip speed ratio lam."""
    r = ROTORS[kind]
    lam = np.asarray(lam, float)
    if r["vert"]:                                # simple curve through the best point (reviews give 0.35 to 0.45 and 0.15 to 0.25)
        return np.clip(r["cp"] * (1 - ((lam / r["lam"] - 1) / 0.75) ** 2), 0, None)
    return np.interp(lam, _L, _CP[kind], right=0)


def induction(cp):
    """a from Cp = 4 a (1 - a)^2, the branch below 1/3. Works for arrays."""
    cp = np.minimum(np.asarray(cp, float), BETZ - 1e-9)
    lo, hi = np.zeros_like(cp), np.full_like(cp, 1 / 3)
    for _ in range(50):
        m = (lo + hi) / 2
        low = 4 * m * (1 - m) ** 2 < cp
        lo, hi = np.where(low, m, lo), np.where(low, hi, m)
    return (lo + hi) / 2


CLASSES = {"I": (10.0, 50.0), "II": (8.5, 42.5), "III": (7.5, 37.5)}         # IEC 61400-1: mean speed, 10 min extreme of 50 years, m/s

# ------------------------------------------------------------------ cost
REF = dict(P=3300.0, D=148.0, H=100.0)
LAND = dict(blades=282, pitch=13, hub=42, structure=76, drivetrain=236, electrical=137, yaw=28, tower=276,
            development=36, engineering=14, foundation=120, roads=47, assembly=100, grid=72, transport=194, soft=295)      # USD/kW [2]
SEA_FIX = dict(turbine=1487, tower=283, array=251, export=227, substation=243, scour=25, substructure=764, development=123, installation=830, lease=167, soft=1012)
SEA_FLOAT = dict(turbine=1487, tower=283, array=301, export=171, substation=243, substructure=1541, mooring=651, installation=1058, development=123, lease=167, soft=1325)
SMALL = {20.0: 8665.0, 100.0: 6800.0, 1500.0: 3362.0}                             # USD/kW for all [2]
OPEX = {"land": 43.0, "fixed": 135.0, "floating": 108.0, "small": 41.0}              # USD/kW and year [2]
TI_CLASS_SHARE = 0.5          # share of blade and tower cost that grows with the extreme wind load: teaching value, no source


def _grow(P, D, H):
    """How each part grows with rating P (kW), rotor D (m) and hub height H (m), from the formulas of [3]."""
    A, R = math.pi * D ** 2 / 4, D / 2
    return dict(blades=0.4019 * R ** 3 + 2.7445 * R ** 2.5025, pitch=D ** 2.6578, hub=R ** 2.53, structure=D ** 1.953,
                drivetrain=16.45 * P ** 1.249 + 65 * P + 0.01 * D ** 2.887, electrical=P, yaw=D ** 2.964, tower=0.2694 * A * H + 1779,
                development=P, engineering=P, foundation=(H * A) ** 0.4037, roads=P * (2.17e-6 * P ** 2 - 0.0145 * P + 69.54) if P < 5000 else P * 51.3,
                assembly=(H * D) ** 1.1736, grid=P, transport=0.5 * P / REF["P"] + 0.5 * R ** 2.53 / (REF["D"] / 2) ** 2.53)


_G0 = _grow(**REF)


def cost(P_kW, D, H, where="land", cls="III", depth=34.0, factor=1.0):
    """Investment in USD for one turbine with its share of the wind farm. Returns (total, parts)."""
    P = P_kW
    strong = 1 + TI_CLASS_SHARE * ((CLASSES.get(cls, (0, 50.0))[1] / 42.5) ** 2 - 1)          # the reference turbine stands in class II wind
    if P < 1500:                                     # small turbines: only the total is known
        x = sorted(SMALL); u = float(np.exp(np.interp(math.log(max(P, 5.0)), np.log(x), np.log([SMALL[i] for i in x]))))
        area = (math.pi * D ** 2 / 4 / P) / 6.0      # reference turbines have about 6 m2 of rotor for each kW (167 W/m2)
        if P > 100:
            area = (math.pi * D ** 2 / 4 / P) / float(np.interp(math.log(P), [math.log(100), math.log(1500)], [6.0, 3.1]))
        H0 = float(np.interp(math.log(P), [math.log(20), math.log(100), math.log(1500)], [30.0, 40.0, 80.0]))      # hub height of the reference turbines
        parts = {"turbine and farm": u * P * (0.35 + 0.40 * area + 0.25 * H / H0) * factor}            # shares of rotor and tower: teaching values, no source
        return sum(parts.values()), parts
    g = _grow(P, D, H)
    land = {n: LAND[n] * REF["P"] * g[n] / _G0[n] for n in g}
    land["blades"] *= strong; land["tower"] *= strong
    if where == "land":
        hard = sum(land.values())
        parts = dict(rotor=land["blades"] + land["pitch"] + land["hub"], nacelle=land["structure"] + land["drivetrain"] + land["electrical"] + land["yaw"], tower=land["tower"],
                     foundation=land["foundation"], transport_assembly=land["transport"] + land["assembly"] + land["roads"], grid_and_planning=land["grid"] + land["development"] + land["engineering"],
                     soft=hard * LAND["soft"] / (sum(LAND.values()) - LAND["soft"]))
    else:
        t0 = {n: LAND[n] * REF["P"] * v / _G0[n] for n, v in _grow(12000.0, 216.0, 137.0).items()}
        s1 = 1 + TI_CLASS_SHARE * ((50 / 42.5) ** 2 - 1)
        nac = ("pitch", "hub", "structure", "drivetrain", "electrical", "yaw")
        r = (land["blades"] + sum(land[n] for n in nac)) / (t0["blades"] * s1 + sum(t0[n] for n in nac))
        q = SEA_FIX if where == "fixed" else SEA_FLOAT
        each = (12000.0 / P) ** 0.5                   # half of the work at sea is per turbine, not per kW: teaching value, no source
        deep = 0.5 + 0.5 * depth / 34.0 if where == "fixed" else 1.0          # teaching value, no source
        parts = dict(turbine=q["turbine"] * 12000 * r, tower=q["tower"] * 12000 * land["tower"] / (t0["tower"] * s1), substructure=(q["substructure"] + q.get("mooring", 0)) * P * deep * each,
                     installation=q["installation"] * P * each, grid_and_planning=(q["array"] + q["export"] + q["substation"] + q.get("scour", 0) + q["development"] + q["lease"]) * P)
        parts["soft"] = sum(parts.values()) * q["soft"] / (sum(q.values()) - q["soft"])
    parts = {n: x * factor for n, x in parts.items()}
    return sum(parts.values()), parts


def polar(alpha_deg):
    """Teaching airfoil: straight lift line, soft stall, small drag. Not a real section."""
    a = np.asarray(alpha_deg, float)
    cl = 0.11 * (a + 4)
    top = 0.11 * 16
    cl = np.where(a > 9, top - (top - 0.11 * 13) * np.exp(-(a - 9) / 3) , cl)
    cl = np.where(a > 14, np.maximum(cl - 0.05 * (a - 14), 0.7), cl)
    cl = np.maximum(cl, -0.8)
    cd = 0.0085 + 0.00012 * (a - 4) ** 2 + np.where(a > 12, 0.012 * (a - 12), 0)
    return cl, np.minimum(cd, 1.2)


def bem(b, lam, pitch=0.0):
    """Cp and Ct of a blade at tip speed ratio lam: momentum theory with tip loss, solved for the angle phi of each ring."""
    R, B, r, c = b["R"], b["B"], b["r"], b["chord"]
    s = B * c / (2 * np.pi * r); lr = lam * r / R; th = np.radians(b["twist"] + pitch)

    def both(phi):
        cl, cd = polar(np.degrees(phi - th))
        cn, ct = cl * np.cos(phi) + cd * np.sin(phi), cl * np.sin(phi) - cd * np.cos(phi)
        F = 2 / np.pi * np.arccos(np.clip(np.exp(-B / 2 * (R - r) / (r * np.sin(phi))), 0, 1)); F = np.maximum(F, 1e-3)
        k = s * cn / (4 * F * np.sin(phi) ** 2)
        a = np.where(k < 2 / 3, k / (1 + k), 0)
        g1, g2, g3 = 2 * F * k - (10 / 9 - F), 2 * F * k - F * (4 / 3 - F), 2 * F * k - (25 / 9 - 2 * F)
        g3 = np.where(np.abs(g3) < 1e-6, 1e-6, g3)
        a = np.where(k < 2 / 3, a, (g1 - np.sqrt(np.maximum(g2, 1e-9))) / g3)               # Buhl correction for a heavily loaded rotor
        kp = s * ct / (4 * F * np.sin(phi) * np.cos(phi)); ap = kp / (1 - kp)
        return a, ap, cn, ct, np.sin(phi) / (1 - a) - np.cos(phi) / (lr * (1 + ap))
    lo, hi = np.full_like(r, 1e-3), np.full_like(r, np.pi / 2 - 1e-3)
    f0 = both(lo)[4]
    for _ in range(60):
        m = (lo + hi) / 2; f = both(m)[4]
        same = np.sign(f) == np.sign(f0)
        lo, hi = np.where(same, m, lo), np.where(same, hi, m)
    phi = (lo + hi) / 2; a, ap, cn, ct, _ = both(phi)
    W2 = (1 - a) ** 2 + (lr * (1 + ap)) ** 2                # relative speed squared / v squared
    dT, dQ = B * c * cn * W2 * b["dr"], B * c * ct * W2 * r * b["dr"]
    return dict(cp=float(dQ.sum() * lam / R / (np.pi * R ** 2)), ct=float(dT.sum() / (np.pi * R ** 2)), a=a, alpha=np.degrees(phi - th),
                root_moment=float((dT * (r - r[0])).sum() / B / (np.pi * R ** 3)))          # x 0.5 rho v^2 pi R^3


def library():
    """Published power curves: list of dict(name, kind, where, P (kW), D (m), v (m/s), p (kW)). They are for an air density of 1.225 kg/m3."""
    return json.loads((Path(__file__).parent / "wind_library.json").read_text(encoding="utf-8"))["turbines"]
