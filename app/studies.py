"""Plant designer: names, pictures and files of the parametric studies. No calculation here.
MEC 526 Renewable Energy. Dr. Muhammad Saeed, saeed.aarib@gmail.com"""
import io, json, re, zipfile

import numpy as np
import pandas as pd

INK, TEAL, ORANGE, GREY = "#16323B", "#1F6F78", "#D9822B", "#5A6F76"
COLORS = [TEAL, ORANGE, "#8E6BBF", "#1D5C8F", "#B5473C", "#6B8E23"]
GREYS = ["#111111", "#666666", "#999999", "#333333", "#808080", "#B0B0B0"]
MARKS, DASH = ["o", "s", "^", "D", "v", "P"], ["-", "--", "-.", ":", (0, (5, 1)), (0, (3, 1, 1, 1))]
NOTE = "First design with simple models at the design point. Not validated."

# results: name, group, digits
OUT = {
    "eta": ("Efficiency of the power block, %", "Cycle", 2), "ex": ("Exergy efficiency of the cycle, %", "Cycle", 2), "w": ("Net work, kJ/kg", "Cycle", 1), "flow": ("CO₂ flow, kg/s", "Cycle", 0), "W_t": ("Turbine power, MW", "Cycle", 1),
    "W_c": ("Main compressor power, MW", "Cycle", 1), "W_r": ("Second compressor power, MW", "Cycle", 1), "bwr": ("Back work ratio, %", "Cycle", 1), "q_cyc": ("Heat to the cycle, MW", "Cycle", 1), "q_cool": ("Heat to the air, MW", "Cycle", 1),
    "split": ("Split, %", "Cycle", 1), "p_low": ("Low pressure, bar", "Cycle", 1), "T_in": ("CO₂ into the salt heater, °C", "Cycle", 0), "T_turb_out": ("Turbine outlet, °C", "Cycle", 0), "T_comp_out": ("Main compressor outlet, °C", "Cycle", 0), "rho1": ("Density at the compressor inlet, kg/m³", "Cycle", 0),
    "recup": ("Heat in the recuperators, MW", "Heat exchangers", 0), "rec_ratio": ("Recuperated heat / heat from the salt", "Heat exchangers", 2), "ua": ("Size of the recuperators UA, MW/K", "Heat exchangers", 2), "ua_cold": ("UA of the cold recuperator, MW/K", "Heat exchangers", 2), "ua_hot": ("UA of the hot recuperator, MW/K", "Heat exchangers", 2),
    "ua_cooler": ("UA of the air cooler, MW/K", "Heat exchangers", 2), "ua_heater": ("UA of the salt heater, MW/K", "Heat exchangers", 2),
    "ex_loss": ("Exergy lost in the cycle, MW", "Exergy", 1), "ex_rec": ("Exergy lost in the recuperators, MW", "Exergy", 1), "ex_mach": ("Exergy lost in turbine and compressors, MW", "Exergy", 1), "ex_cooler": ("Exergy lost in the cooler, MW", "Exergy", 1), "ex_heater": ("Exergy lost in the salt heater, MW", "Exergy", 2),
    "GWh": ("Electricity, GWh per year", "Plant", 1), "CF": ("Capacity factor", "Plant", 3), "flh": ("Full load hours, h per year", "Plant", 0), "sun_to_el": ("Sunlight to electricity, % of the year", "Plant", 2), "lost": ("Heat not used, %", "Plant", 1), "GWh_km2": ("Electricity for each km² of land, GWh/km²", "Plant", 1), "per_1000": ("Electricity for 1000 mirrors, GWh per year", "Plant", 1),
    "n": ("Heliostats", "Field and receiver", 0), "mirror_area": ("Mirror area, 1000 m²", "Field and receiver", 0), "m2_kW": ("Mirror area for each kW, m²/kW", "Field and receiver", 2), "land": ("Land of the circle, km²", "Field and receiver", 2), "field_noon": ("Field efficiency at noon, 21 March, %", "Field and receiver", 1), "field_year": ("Field efficiency of the year, %", "Field and receiver", 1),
    "area": ("Receiver area, m²", "Field and receiver", 0), "eta_rec": ("Receiver efficiency", "Field and receiver", 3), "light": ("Light on the receiver, MW", "Field and receiver", 0), "q_rec": ("Heat from the receiver, MW", "Field and receiver", 0),
    "salt": ("Salt, t", "Storage", 0), "volume": ("Hot tank, m³", "Storage", 0), "T_cold": ("Cold salt, °C", "Storage", 0),
    "LCOE": ("Cost of electricity, USD/MWh", "Cost", 1), "capex": ("Investment, million USD", "Cost", 1), "usd_kW": ("Investment for each kW, USD/kW", "Cost", 0), "block_usd_kW": ("Power block, USD/kW", "Cost", 0), "block_MUSD": ("CO₂ power block, million USD", "Cost", 1), "recup_MUSD": ("Recuperators, million USD", "Cost", 1),
    "field_share": ("Mirrors and land work, % of the equipment", "Cost", 1), "salt_share": ("Salt and tanks, % of the equipment", "Cost", 1)}
CYCLE_ONLY = {k for k, v in OUT.items() if v[1] in ("Cycle", "Heat exchangers", "Exergy", "Storage")} | {"eta_rec", "block_usd_kW", "block_MUSD", "recup_MUSD"}
FIXED_NO = {k for k, v in OUT.items() if v[1] in ("Cycle", "Heat exchangers", "Exergy") and k not in ("eta", "q_cyc")} | {"block_MUSD", "recup_MUSD"}

# values that a study can change: name, smallest, largest, from, to, needs a CO2 cycle, step of the sensitivity
X = {"SM": ("Solar multiple", 1.0, 6.0, 1.0, 4.0, 0, .24), "hours": ("Storage, h", 0.0, 18.0, 0.0, 15.0, 0, 1.0), "H": ("Tower height, m", 80.0, 300.0, 140.0, 240.0, 0, 18.0), "mirror": ("One mirror, m²", 20.0, 200.0, 40.0, 160.0, 0, 10.0), "clean": ("Clean mirrors, %", 60.0, 100.0, 80.0, 98.0, 0, 4.0),
     "P": ("Electric power, MW", 5.0, 150.0, 20.0, 100.0, 0, 5.0), "sun_pc": ("Sunlight, % of the present year", 70.0, 130.0, 80.0, 120.0, 0, 10.0), "dni_design": ("DNI at the design point, W/m²", 500.0, 1000.0, 650.0, 950.0, 0, 85.0), "T_hot": ("Hot salt, °C", 450.0, 750.0, 500.0, 600.0, 0, 10.0),
     "eta": ("Efficiency of the fixed block, %", 20.0, 55.0, 32.0, 48.0, -1, 2.0), "T_cold": ("Cold salt, °C", 260.0, 450.0, 280.0, 400.0, -1, 10.0),
     "T1": ("Compressor inlet, °C", 32.0, 60.0, 32.0, 55.0, 1, 5.0), "p_low": ("Low pressure, bar", 75.0, 130.0, 75.0, 120.0, 1, 5.0), "p_high": ("High pressure, bar", 150.0, 320.0, 180.0, 300.0, 1, 25.0), "T4": ("Turbine inlet, °C", 400.0, 735.0, 450.0, 550.0, 1, 10.0),
     "split": ("Split, %", 5.0, 50.0, 10.0, 45.0, 2, 3.0), "pinch": ("Pinch of the recuperators, K", 5.0, 70.0, 5.0, 50.0, 1, 3.0), "dp": ("Pressure loss in each heat exchanger, %", 0.0, 4.0, 0.0, 3.0, 1, 0.5), "eta_c": ("Compressor efficiency, %", 60.0, 95.0, 75.0, 92.0, 1, 3.0), "eta_t": ("Turbine efficiency, %", 60.0, 97.0, 80.0, 95.0, 1, 3.0),
     "pr_mirror": ("Price of mirrors, USD/m²", 0.0, 500.0, 60.0, 200.0, 0, 13.0), "pr_salt_t": ("Price of salt and tanks, USD/t", 0.0, 10000.0, 1000.0, 4000.0, 0, 255.0), "pr_heater_UA": ("Price of the salt heater, USD per W/K", 0.0, 20.0, 1.0, 8.0, 1, .35), "pr_interest": ("Interest, % per year", 0.0, 20.0, 2.0, 12.0, 0, .7), "pr_years": ("Life of the plant, years", 5.0, 40.0, 15.0, 35.0, 0, 2.5)}

INPUT = dict(country=("Country", ""), lat=("Latitude", "°N"), lon=("Longitude", "°E"), source=("Sunlight", ""), dni_map=("DNI of the map", "kWh/m² per year, 0 = not scaled"), P=("Electric power", "MW"), block=("Power block", ""), eta=("Efficiency of the power block", "%"), SM=("Solar multiple", ""), hours=("Storage", "h"), H=("Tower height", "m"),
             mirror=("One mirror", "m²"), clean=("Clean mirrors", "%"), T_hot=("Hot salt", "°C"), T_cold=("Cold salt", "°C"), dni_design=("DNI at the design point", "W/m²"), T1=("Compressor inlet", "°C"), p_low=("Low pressure", "bar"), p_high=("High pressure", "bar"), T4=("Turbine inlet", "°C"), split=("Split to the second compressor", "%"),
             eta_c=("Compressor efficiency", "%"), eta_t=("Turbine efficiency", "%"), pinch=("Pinch of the recuperators", "K"), dp=("Pressure loss in each heat exchanger side", "%"))
PRICE = dict(mirror="Mirrors, USD/m²", site="Land work, USD/m² of mirrors", tower="Tower, first factor, USD", tower_exp="Tower, exponent, 1/m", receiver="Receiver of the reference area, USD", receiver_ref="Reference area, m²", receiver_exp="Receiver, exponent",
             salt_t="Salt and tanks, USD per t of salt", steam_block="Fixed power block, USD/kW", bop="Other equipment, USD/kW", heater_UA="Salt to CO₂ heater, USD per W/K", contingency="Unforeseen, %", epc="Engineering and owner, %",
             om_fixed="Operation, USD/kW per year", om_var="Operation, USD/MWh", interest="Interest, % per year", years="Life of the plant, years")
CYC = ("T1", "p_low", "p_high", "T4", "split", "eta_c", "eta_t", "pinch", "dp")
SHORT = {None: "Fixed block", "simple": "Simple CO₂ cycle", "recompression": "Recompression CO₂ cycle"}


def used_inputs(v, kind):
    return [k for k in INPUT if k in v and (kind or k not in CYC) and not (kind and k in ("eta", "T_cold")) and not (kind == "simple" and k == "split")]


def name(k):
    return OUT[k][0] if k in OUT else X[k][0]


def bare(t):
    """name without its unit"""
    a, _, b = t.rpartition(", ")
    return a if a and len(b) < 26 else t


def g_(x):
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:.4g}"


def slug(t):
    t = t.replace("₂", "2").replace("²", "2").replace("³", "3").replace("°", "").replace("%", "percent")
    return re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_")[:60]


# ---------------------------------------------------------------- pictures
STYLE = dict(width=90, font=8, color=True, grid=True, dpi=300, fmt="PNG", letters=True)
FORMATS = {"PNG": ("png", "image/png"), "PDF": ("pdf", "application/pdf"), "SVG": ("svg", "image/svg+xml"), "TIFF": ("tiff", "image/tiff")}


def _pal(st):
    return COLORS if st["color"] else GREYS


def ax_curves(a, c, k, st, rel=False, color=0, label=None):
    """one result against the changed value, one line for each second value"""
    pal = _pal(st)
    groups = c.get("groups") or [None]
    for i, g in enumerate(groups):
        R = [r for r in c["rows"] if r.get("_g") == g]
        x, y = [r["_x"] for r in R], [r.get(k, np.nan) for r in R]
        y = [np.nan if q is None else q for q in y]
        if rel:
            b = c["base"].get(k) or np.nan
            y = [100 * (q / b - 1) for q in y]
        j = i + color
        a.plot(x, y, linestyle=DASH[j % 6], marker=MARKS[j % 6], color=pal[j % 6], lw=1.4, ms=3.6, label=label or (None if g is None else c["glabel"].format(g if isinstance(g, str) else f"{g:g}")))
    a.set_xlabel(c["xname"])
    a.margins(y=.1)
    if st["grid"]:
        a.grid(alpha=.3, lw=.5)


def legend(a, size, handles=None, twin=None):
    """A legend that never lies on a curve: if no corner is free, the axis gets more room at the top."""
    k = dict(fontsize=size, frameon=False)
    g = a.legend(handles, [q.get_label() for q in handles], **k) if handles else a.legend(**k)
    a.figure.figure.draw_without_rendering(); box = g.get_window_extent().padded(3)
    for b in (a, twin):
        for q in b.get_lines() if b else ():
            p = q.get_transform().transform(np.column_stack([np.asarray(z, float) for z in q.get_data()]))
            if len(p) > 1:
                t = np.linspace(0, len(p) - 1, 40 * len(p)); p = np.column_stack([np.interp(t, range(len(p)), p[:, m]) for m in (0, 1)])
                if ((p[:, 0] > box.x0) & (p[:, 0] < box.x1) & (p[:, 1] > box.y0) & (p[:, 1] < box.y1)).any():
                    h = box.height / a.get_window_extent().height
                    for z in (a, twin):
                        if z:
                            lo, hi = z.get_ylim(); z.set_ylim(lo, lo + (hi - lo) / max(.4, 1 - h - .01))
                    g.set_loc("upper right"); return


def draw_curve(k):
    def f(fig, st, c):
        a = fig.subplots(); ax_curves(a, c, k, st); a.set_ylabel(name(k))
        if c.get("groups"):
            legend(a, st["font"] - 1)
    return f


def draw_two(k1, k2):
    def f(fig, st, c):
        a = fig.subplots(); b = a.twinx(); pal = _pal(st)
        ax_curves(a, c, k1, st, color=0, label=name(k1)); ax_curves(b, c, k2, {**st, "grid": False}, color=1, label=name(k2))
        a.set_ylabel(name(k1), color=pal[0]); b.set_ylabel(name(k2), color=pal[1]); a.tick_params(axis="y", colors=pal[0]); b.tick_params(axis="y", colors=pal[1])
        if not st["color"]:
            legend(a, st["font"] - 1, [*a.get_lines(), *b.get_lines()], b)
    return f


def draw_rel(keys):
    def f(fig, st, c):
        a = fig.subplots()
        for i, k in enumerate(keys[:6]):
            ax_curves(a, c, k, st, rel=True, color=i, label=name(k))
        a.axhline(0, color=GREY, lw=.8); a.set_ylabel("change against the present design, %"); legend(a, st["font"] - 1.5)
    return f


def draw_map(k, over=None):
    def f(fig, st, c):
        a = fig.subplots(); xs, ys = c["xs"], c["ys"]
        grid = lambda q: np.array([[np.nan if r.get(q) is None else r.get(q, np.nan) for r in c["rows"][i * len(xs):(i + 1) * len(xs)]] for i in range(len(ys))], float)
        Z = grid(k); q = np.ma.masked_invalid(Z)
        if q.count() < 4 or np.ptp(q.compressed()) == 0:
            a.text(.5, .5, "no change", ha="center", transform=a.transAxes); return
        lo, hi = np.nanmin(Z), np.nanmax(Z)
        if k == "LCOE":
            hi = min(hi, 2 * lo)
        from matplotlib.ticker import MaxNLocator
        lev = MaxNLocator(12, steps=[1, 2, 2.5, 5, 10]).tick_values(lo, hi)
        m = a.contourf(xs, ys, q, lev, cmap="viridis" if st["color"] else "Greys", extend="max" if lev[-1] < np.nanmax(Z) else "neither")
        b = fig.colorbar(m, ax=a); b.set_label(name(k)); b.ax.tick_params(labelsize=st["font"] - 1)
        n = k if over is None else over
        W = np.ma.masked_invalid(grid(n))
        l2 = [t for t in MaxNLocator(6).tick_values(W.min(), hi if n == k else W.max()) if W.min() * (1 + 1e-6) + 1e-9 < t < W.max()]
        l = a.contour(xs, ys, W, l2 or 3, colors="white" if over is None and st["color"] else "black", linewidths=.8); a.clabel(l, fontsize=st["font"] - 1, fmt=lambda t: g_(t))
        a.plot(c["now"][0], c["now"][1], "o", color="white", mec="black", ms=5, zorder=5)
        a.set(xlabel=c["xname"], ylabel=c["yname"])
        if over is not None:
            a.set_title(f"lines: {name(over)}", fontsize=st["font"], loc="left")
    return f


def draw_tornado(k):
    def f(fig, st, c):
        a = fig.subplots(); b = c["base"][k]; pal = _pal(st)
        size = lambda r: max(abs(r["lo"][k] - b), abs(r["hi"][k] - b)) / abs(b) * 100
        R = sorted((r for r in c["rows"] if r["lo"].get(k) is not None and r["hi"].get(k) is not None and size(r) > .05), key=size)
        for i, r in enumerate(R):
            d = [100 * (r[q][k] / b - 1) for q in ("lo", "hi")]
            both = d[0] * d[1] > 0                                    # both changes to the same side: the smaller bar lies on top
            for q in sorted((0, 1), key=lambda q: -abs(d[q])):
                a.barh(i, d[q], color=pal[q], height=.62 if not both or abs(d[q]) == max(map(abs, d)) else .34)
        a.set_yticks(range(len(R)), [f"{SHORTX.get(r['key'], X[r['key']][0].split(',')[0])}: {g_(r['vlo'])} / {g_(r['vhi'])}" for r in R]); a.axvline(0, color=INK, lw=.8); a.margins(y=.02)
        a.set_xlabel("change against the present design, %"); a.set_title(f"{name(k)}: now {g_(b)}", fontsize=st["font"], loc="left")
        from matplotlib.patches import Patch
        fig.legend(handles=[Patch(color=pal[0], label="smaller value"), Patch(color=pal[1], label="larger value")], fontsize=st["font"] - 1, frameon=False, loc="outside lower right", ncol=2)
        if st["grid"]:
            a.grid(axis="x", alpha=.3, lw=.5); a.set_axisbelow(True)
    return f


def draw_hist(fig, st, c):
    a = fig.subplots(); L = np.array(c["LCOE"]); p = np.percentile(L, [10, 50, 90]); pal = _pal(st)
    a.hist(L, 45, color=pal[0], alpha=.75, weights=np.full(len(L), 100 / len(L)))
    for q, t in zip(p, ("P10", "P50", "P90")):
        a.axvline(q, color=pal[1], lw=1.3, ls="--"); a.annotate(f"{t}\n{q:.0f}", (q, 1), xycoords=("data", "axes fraction"), xytext=(0, 2), textcoords="offset points", fontsize=st["font"] - 1, va="bottom", ha={"P10": "right", "P50": "center", "P90": "left"}[t])
    a.axvline(c["base"], color=INK, lw=1.3); a.set(xlabel=name("LCOE"), ylabel="share of all cases, %")


def draw_rank(fig, st, c):
    a = fig.subplots(); R = sorted(c["share"].items(), key=lambda q: abs(q[1])); pal = _pal(st)
    a.barh([c["names"][k] for k, _ in R], [v for _, v in R], color=[pal[1] if v > 0 else pal[0] for _, v in R]); a.axvline(0, color=INK, lw=.8); a.set_xlabel("rank correlation with the cost of electricity"); a.set_xlim(-1, 1)


def draw_exergy(fig, st, c):
    a = fig.subplots(); pal = _pal(st); N = []
    for q in c["cycles"]:
        N += [n for n in q["ex"] if n not in N]
    w = .8 / len(c["cycles"])
    for i, q in enumerate(c["cycles"]):
        a.barh([j + (i - (len(c["cycles"]) - 1) / 2) * w for j, n in enumerate(N) if n in q["ex"]], [q["ex"][n] for n in N if n in q["ex"]], height=w * .92, color=pal[i], label=f"{q['name'].split(' ')[0]}: efficiency {q['ex_eff']:.1f} %", hatch=None if st["color"] else ("", "//")[i % 2])
    a.set_yticks(range(len(N)), N); a.set_ylim(len(N) + 1.1, -.7); a.set_xlabel("exergy lost, MW"); a.legend(fontsize=st["font"] - 1, frameon=False, loc="lower right").set_in_layout(False)
    if st["grid"]:
        a.grid(axis="x", alpha=.3, lw=.5); a.set_axisbelow(True)


def draw_chain(fig, st, c):
    a = fig.subplots(); pal = _pal(st); n, v = zip(*c["chain"]); left = v[0]
    a.bar(0, v[0], color="#E9A820" if st["color"] else GREYS[3])
    for i, q in enumerate(v[1:-1], 1):
        a.bar(i, q, bottom=left - q, color=pal[4]); left -= q
        a.text(i, left - v[0] * .015, f"−{100 * q / v[0]:.0f} %" if q / v[0] > .005 else "0 %", ha="center", va="top", fontsize=st["font"] - 1)
    a.bar(len(v) - 1, v[-1], color=pal[0]); a.text(len(v) - 1, v[-1], f"{100 * v[-1] / v[0]:.0f} %", ha="center", va="bottom", fontsize=st["font"] - 1)
    a.set_xticks(range(len(n)), [q.replace(" ", "\n", 1) for q in n], fontsize=st["font"] - 1); a.set_ylabel("GWh per year")


def draw_tq(i, h):
    def f(fig, st, c):
        a = fig.subplots(); q = c["cycles"][i]["tq"][h]; pal = _pal(st); x = [q["MW"] * z for z in q["z"]]
        a.plot(x, q["hot"], color=pal[4] if st["color"] else "black", lw=1.6, label="hot side"); a.plot(x, q["cold"], color=pal[0] if st["color"] else "#777777", ls="--", lw=1.6, label="cold side"); a.set(xlabel="heat, MW", ylabel="temperature, °C"); a.set_ylim(a.get_ylim()[0] - .07 * np.ptp(a.get_ylim())); legend(a, st["font"] - 1)
        d = np.array(q["hot"]) - np.array(q["cold"]); j = int(d.argmin()); first = j < len(x) / 4
        a.annotate(f"{d[j]:.0f} K", (x[j], q["cold" if first else "hot"][j]), textcoords="offset points", xytext=(5, -2) if first else (-3, 4), fontsize=st["font"] - 1, ha="left" if first else "right", va="top" if first else "bottom")
        if st["grid"]:
            a.grid(alpha=.3, lw=.5)
    return f


def draw_ts(fig, st, c):
    a = fig.subplots(); a.plot(*c["dome"], color="#999999", lw=.8); pal = _pal(st)
    for i, q in enumerate(c["cycles"]):
        for n, (s, t) in enumerate(q["ts"]):
            a.plot(s, t, color=pal[i], ls=DASH[i], lw=1.4, label=q["name"] if n == 0 else None)
    a.set(xlabel="entropy, kJ/(kg K)", ylabel="temperature, °C"); legend(a, st["font"] - 1)
    if st["grid"]:
        a.grid(alpha=.3, lw=.5)


def pictures(c, keys=None, pair=None, over=None, rel=False):
    """all pictures of one case: list of (id, title, function, caption)"""
    t = c["type"]; cond = c["cond"]
    keys = [k for k in (keys or c["show"]) if k in OUT]
    if t in ("curves", "blocks"):
        L = [q if isinstance(q, str) else f"{q:g}" for q in c.get("groups") or []]
        g = "" if not L else " for " + low(c["glabel"].format(L[0] if len(L) == 1 else ", ".join(L[:-1]) + " and " + L[-1]))
        out = [(k, name(k), draw_curve(k), f"{bare(name(k))} against {low(bare(c['xname']))}{g}. {cond}") for k in keys]
        if pair and pair[0] != pair[1] and not c.get("groups"):
            out.append(("two", f"{name(pair[0])} and {low(name(pair[1]))}", draw_two(*pair), f"{bare(name(pair[0]))} (left) and {low(bare(name(pair[1])))} (right) against {low(bare(c['xname']))}. {cond}"))
        if rel and not c.get("groups") and len(keys) > 1:
            out.append(("relative", "All chosen results together", draw_rel(keys), f"Change of {', '.join(low(bare(name(k))) for k in keys[:6])} against the present design, for different values of {low(bare(c['xname']))}. {cond}"))
        return out
    if t == "map":
        return [(k, name(k), draw_map(k, over if over != k else None), f"{bare(name(k))} for all pairs of {low(bare(c['xname']))} and {low(bare(c['yname']))}" + (f"; lines: {low(bare(name(over)))}" if over and over != k else "") + f". Circle: present design. White areas are not possible. {cond}") for k in keys]
    if t == "sens":
        return [(k, name(k), draw_tornado(k), f"Change of the {low(bare(name(k)))} when one value changes and all others stay. Values without an effect are not drawn. The labels show the smaller and the larger value. {cond}") for k in keys]
    if t == "unc":
        p = np.percentile(c["LCOE"], [10, 50, 90])
        r = "; ".join(f"{c['names'][k]} {a:+g} to {b:+g} %" for k, (a, b) in c["ranges"].items())
        return [("spread", "Spread of the cost of electricity", draw_hist, f"Cost of electricity in {len(c['LCOE'])} random cases. Solid line: present design. P10 {p[0]:.0f}, P50 {p[1]:.0f}, P90 {p[2]:.0f} USD/MWh. Ranges (triangular): {r}. {cond}"),
                ("rank", "Which uncertainty matters most", draw_rank, f"Rank correlation between each uncertain value and the cost of electricity. {cond}")]
    out = [("exergy", "Exergy lost in each part", draw_exergy, f"Exergy lost in each part of the cycle. The surroundings are the cooling air, 12 K colder than the compressor inlet. {cond}")] if c["cycles"] else []
    out += [("chain", "From sunlight to electricity", draw_chain, f"Energy of one year from the sunlight on the mirrors to the electricity. {cond}")]
    if c["cycles"]:
        out.append(("Ts", "T-s diagram", draw_ts, f"Temperature and entropy of the CO₂. {cond}"))
        for i, q in enumerate(c["cycles"]):
            out += [(f"tq{i}_{slug(h)}", f"{q['name']}: {h}", draw_tq(i, h), f"Temperatures inside the {h} of the {low(q['name'])}. {cond}") for h in q["tq"]]
    return out


def low(t):
    return t if t[:3] in ("CO₂", "UA ", "DNI", "T-s") else t[0].lower() + t[1:]


SHORTX = {"dp": "Pressure losses", "sun_pc": "Sunlight of the year", "pinch": "Pinch", "pr_heater_UA": "Price of the salt heater"}


def _size(c, id_, st, wide=1.0):
    w = (max(st["width"], 130) if c["type"] == "sens" else st["width"]) / 25.4 * wide          # long names need space
    n = len(c["rows"]) if c["type"] == "sens" else 0
    r = .8 if c["type"] == "map" else .72
    return w, max(w * r, .2 * n * st["font"] / 8 + .7)


def render(c, pic, st, fmt=None, dpi=None):
    import matplotlib
    from matplotlib.figure import Figure
    fmt = fmt or st["fmt"]
    with matplotlib.rc_context({"font.size": st["font"], "axes.linewidth": .7, "xtick.major.width": .7, "ytick.major.width": .7, "font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42, "axes.unicode_minus": True}):
        f = Figure(figsize=_size(c, pic[0], st), layout="constrained"); pic[2](f, st, c)
        for a in f.axes:
            for s in ("top", "right"):
                if len(f.axes) == 1:
                    a.spines[s].set_visible(False)
        b = io.BytesIO(); kw = {"pil_kwargs": {"compression": "tiff_lzw"}} if fmt == "TIFF" else {}
        f.savefig(b, format=FORMATS[fmt][0], dpi=dpi or st["dpi"], **kw)
    return b.getvalue()


def render_all(c, pics, st, fmt=None):
    """all pictures of a case in one figure with letters (a), (b), ..."""
    import matplotlib
    from matplotlib.figure import Figure
    fmt = fmt or st["fmt"]; pics = pics[:8]; n = len(pics); cols = 1 if n == 1 or c["type"] == "sens" else 2; rows = -(-n // cols)
    with matplotlib.rc_context({"font.size": st["font"], "axes.linewidth": .7, "font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42}):
        w, h = _size(c, "", {**st, "width": 190 / cols if c["type"] != "sens" else 140}); f = Figure(figsize=(w * cols, h * rows), layout="constrained")
        sub = np.atleast_1d(f.subfigures(rows, cols)).ravel()
        for i, (s, p) in enumerate(zip(sub, pics)):
            s.suptitle(f"({'abcdefgh'[i]})", x=.01, ha="left", weight="bold", fontsize=st["font"] + 1); p[2](s, st, c)
        b = io.BytesIO(); kw = {"pil_kwargs": {"compression": "tiff_lzw"}} if fmt == "TIFF" else {}
        f.savefig(b, format=FORMATS[fmt][0], dpi=st["dpi"], **kw)
    return b.getvalue()


# ---------------------------------------------------------------- tables and files
def tables(c):
    """the numbers of a case: list of (sheet, rows)"""
    r_ = lambda q: None if q is None or not np.isfinite(q) else float(f"{q:.6g}")
    have = [k for k in OUT if any(r.get(k) is not None for r in c.get("rows", []))]
    if c["type"] in ("curves", "blocks", "map"):
        head = lambda r: {c["xname"]: r["_x"], **({(c.get("yname") or c["gname"]): r["_g"]} if r.get("_g") is not None else {})}
        return [("Data", [{**head(r), **{name(k): r_(r.get(k)) for k in have}} for r in c["rows"]])]
    if c["type"] == "sens":
        K = [k for k in OUT if k in c["base"]]
        return [("Data", [{"Changed value": X[r["key"]][0], "Present": r["v"], "Used": r[q[0]], **{name(k): r_(r[q[1]].get(k)) for k in K}} for r in c["rows"] for q in (("vlo", "lo"), ("vhi", "hi"))]), ("Present design", [{"Result": name(k), "Value": r_(c["base"][k])} for k in K])]
    if c["type"] == "unc":
        p = np.percentile(c["LCOE"], [5, 10, 25, 50, 75, 90, 95])
        return [("Summary", [{"Result": "Present design, USD/MWh", "Value": r_(c["base"])}] + [{"Result": f"P{q}, USD/MWh", "Value": r_(v)} for q, v in zip((5, 10, 25, 50, 75, 90, 95), p)]),
                ("Ranges", [{"Uncertain value": c["names"][k], "Low, %": a, "High, %": b, "Rank correlation": r_(c["share"].get(k, 0))} for k, (a, b) in c["ranges"].items()]), ("All cases", [{"USD/MWh": r_(q)} for q in c["LCOE"]])]
    out = [("Energy of the year", [{"Step": a, "GWh per year": r_(b)} for a, b in c["chain"]])]
    for q in c["cycles"]:
        s = "Simple" if q["name"].startswith("Simple") else "Recompression"
        out.append((f"{s} exergy", [{"Part": a, "Exergy lost, MW": r_(b)} for a, b in q["ex"].items()] + [{"Part": "exergy efficiency, %", "Exergy lost, MW": r_(q["ex_eff"])}]))
        for h, t in q["tq"].items():
            out.append((f"{s[:6]} {h}"[:31], [{"heat, MW": r_(t["MW"] * z), "hot side, °C": r_(a), "cold side, °C": r_(b)} for z, a, b in zip(t["z"], t["hot"], t["cold"])]))
    return out


def book(sheets):
    b = io.BytesIO()
    with pd.ExcelWriter(b, engine="xlsxwriter") as w:
        head = w.book.add_format(dict(bold=True, bg_color=TEAL, font_color="white", text_wrap=True, valign="top"))
        for n, rows in sheets:
            d = pd.DataFrame(rows); d.to_excel(w, sheet_name=n[:31], index=False); s = w.sheets[n[:31]]
            for i, q in enumerate(d.columns):
                s.write(0, i, q, head); s.set_column(i, i, min(60, max(12, 2 + max([len(str(q)) // 2] + [len(str(t)) for t in d[q].head(40)]))) if d[q].dtype == object else 15)
            s.freeze_panes(1, 0)
    return b.getvalue()


def case_book(c):
    return book(tables(c) + [("Inputs", [{"Input": INPUT[k][0], "Value": v, "Unit": INPUT[k][1]} for k, v in c["inputs"].items() if k in INPUT] + [{"Input": "Sunlight used", "Value": c["src"], "Unit": ""}, {"Input": "Note", "Value": NOTE, "Unit": ""}, {"Input": "Made with", "Value": "MEC 526 Plant designer, Dr. Muhammad Saeed, saeed.aarib@gmail.com", "Unit": ""}]),
                               ("Prices", [{"Price": PRICE[k], "Value": v} for k, v in c["prices"].items()])])


def case_csv(c):
    return pd.DataFrame(tables(c)[0][1]).to_csv(index=False).encode("utf-8-sig")


def add_case(z, c, opt, st, folder):
    """writes one case in a ZIP file"""
    pics = pictures(c, **opt); e = FORMATS[st["fmt"]][0]
    for p in pics:
        z.writestr(f"{folder}{slug(p[1])}.{e}", render(c, p, st))
    if len(pics) > 1:
        z.writestr(f"{folder}all_together.{e}", render_all(c, pics, st))
    z.writestr(f"{folder}data.xlsx", case_book(c))
    z.writestr(f"{folder}captions.txt", f"{c['name']}\n\n" + "\n\n".join(f"{p[1]}\n{p[3]}" for p in pics) + f"\n\n{NOTE}\nCheck each caption and write it again in your own words.\n")


def case_zip(c, opt, st):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        add_case(z, c, opt, st, "")
    return b.getvalue()


def article_kit(cases, opts, st, title, country, results, inputs, prices, src, price_source):
    """a Word file with tables, figures and captions of all cases. The text of the article is the work of the student"""
    from docx import Document
    from docx.shared import Mm, Pt, RGBColor
    d = Document(); s = d.styles["Normal"]; s.font.name = "Calibri"; s.font.size = Pt(11)
    for q in d.sections:
        q.page_width, q.page_height, q.left_margin, q.right_margin, q.top_margin, q.bottom_margin = Mm(210), Mm(297), Mm(20), Mm(20), Mm(20), Mm(20)
    for i in (0, 1, 2):
        d.styles["Title" if i == 0 else f"Heading {i}"].font.color.rgb = RGBColor(0x16, 0x32, 0x3B)
    d.add_heading(title or "Figures and tables for the article", 0)
    d.add_paragraph("Tables, figures and captions from the MEC 526 Plant designer" + (f", {country}" if country else "") + ". The text of the article is your own work: for each figure write what you see, why it happens, and what it means for your country.")
    p = d.add_paragraph(); p.add_run(NOTE).bold = True

    def table(rows, cap):
        q = d.add_paragraph(); q.add_run(cap).bold = True; q.paragraph_format.keep_with_next = True
        K = list(rows[0]); t = d.add_table(rows=1, cols=len(K)); t.style = "Light Grid Accent 1"
        for c_, k in zip(t.rows[0].cells, K):
            c_.text = k
        for r in rows:
            for c_, k in zip(t.add_row().cells, K):
                c_.text = str(r[k])
        d.add_paragraph()
    d.add_heading("Tables", 1)
    table([{"Input": INPUT[k][0], "Value": g_(v) if isinstance(v, (int, float)) else str(v), "Unit": INPUT[k][1]} for k, v in inputs.items() if k in INPUT] + [{"Input": "Sunlight used", "Value": src, "Unit": ""}], "Table 1. Inputs of the design.")
    table([{"Result": name(k), "Value": f"{v:,.{OUT[k][2]}f}"} for k, v in ((k, results[k]) for k in OUT if k in results)], "Table 2. Results of the design.")
    table([{"Price": PRICE[k], "Value": g_(v)} for k, v in prices.items()] + [{"Price": "Source of changed prices", "Value": price_source or "start values of the app: name their sources from step 4"}], "Table 3. Prices.")
    d.add_heading("Figures", 1); n = 0
    small = {**st, "width": max(st["width"], 120), "font": max(st["font"], 9)}
    for c, o in zip(cases, opts):
        d.add_heading(c["name"], 2)
        for q in pictures(c, **o):
            n += 1; d.add_picture(io.BytesIO(render(c, q, small, "PNG", 200)), width=Mm(min(max(small["width"], 130 if c["type"] == "sens" else 0), 165))); d.paragraphs[-1].paragraph_format.keep_with_next = True
            r = d.add_paragraph(); r.add_run(f"Figure {n}. ").bold = True; r.add_run(q[3]).font.size = Pt(9.5)
        d.add_paragraph("What do you see? Why does it happen? What does it mean for your country?").runs[0].italic = True
    b = io.BytesIO(); d.save(b)
    return b.getvalue()
