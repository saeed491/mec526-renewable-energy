import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import io, types, zipfile
from common import *
from release import *
import numpy as np
import plotly.graph_objects as go
import studies as Z

setup()
st.markdown("<style>div[data-testid='stMetricValue'] {font-size: 1.45rem;}</style>", unsafe_allow_html=True)
st.title("Plant designer")
st.markdown("Design a solar tower with a CO₂ cycle for your place: size it, run parametric studies, find the best design and download your results.")
if not is_open(4):
    st.info("🔒 The plant designer opens with session 4. Your lecturer opens it during the course.")
    with st.expander("Lecturer: open it with your password"):
        with st.form("pd_login", border=False):
            w = st.text_input("Password", type="password")
            if st.form_submit_button("Open", type="primary"):
                time.sleep(1)
                if login(w):
                    st.rerun()
                st.error("Wrong password, or no password is set.")
    st.stop()


# ---------------------------------------------------------------- calculation code (from the course material of session 4)
@st.cache_resource(show_spinner="Loading the calculation ...")
def load_engine(stamp, _files):
    c = types.ModuleType("csp")
    exec(compile(_files["csp.py"].decode().replace("from . import download as dl", "dl = None"), "csp.py", "exec"), c.__dict__)
    e = types.ModuleType("engine")
    e.csp = c
    exec(compile(_files["engine.py"].decode(), "engine.py", "exec"), e.__dict__)
    d = np.load(io.BytesIO(_files["class.npz"]))
    e.class_data = d["dni"].astype(float), d["T_air"].astype(float)
    return e


files = bundle({"id": "s04_engine", "session": 4})
if files is None:
    st.error("The calculation cannot be opened. Please tell your lecturer.")
    st.stop()
STAMP = (CONTENT / "s04_engine.bin").stat().st_mtime
E = load_engine(STAMP, files)

# ---------------------------------------------------------------- values that stay when you change the step or the page
DEFAULT = dict(lat=23.57, lon=53.71, source="Class example (near the Shams 1 plant, UAE)", dni_map=0, P=50.0, block="Fixed efficiency (as in notebook 02)", eta=40.0, SM=2.4, hours=10.0, H=180, mirror=100,
               clean=95, T_hot=565, T_cold=290, dni_design=850, T1=45.0, p_low=90.0, p_high=250.0, T4=550.0, split=30.0, eta_c=85.0, eta_t=90.0, pinch=10.0, dp=1.0,
               country="", why="", cf_min=40, land_max=0.0, price_source="", agree=False)
DEFAULT.update({"pr_" + k: float(v) for k, v in E.PRICES.items()})
S = st.session_state
keep = S.setdefault("pd_keep", {})
new_ = S.pop("ue_to_pd", None)      # a place from the page "UAE energy sites"
if new_:
    keep.update(lat=float(new_["lat"]), lon=float(new_["lon"]), why=new_["why"], source="NASA POWER for my place", dni_map=0)
    S.update(pd_lat=keep["lat"], pd_lon=keep["lon"], pd_why=keep["why"], pd_source=keep["source"], pd_dni_map=0)
for k, v in DEFAULT.items():
    S["pd_" + k] = S.get("pd_" + k, keep.get(k, v))
    keep[k] = S["pd_" + k]
V = {**{k: S["pd_" + k] for k in DEFAULT}, "sun_pc": 100.0}
BLOCKS = {"Fixed efficiency (as in notebook 02)": None, "Simple CO₂ cycle": "simple", "Recompression CO₂ cycle": "recompression"}
SOURCES_H = ["Class example (near the Shams 1 plant, UAE)", "NASA POWER for my place", "My file from Google Drive (nasa_....json)"]
STEPS = ["1 Place and plant", "2 CO₂ cycle", "3 Parametric study", "4 Optimization", "5 Download"]
NOTE = "First design with simple models at the design point. Not validated."


def num(label, key, lo, hi, step, help=None, where=st, fmt=None):
    return where.number_input(label, lo, hi, step=step, key="pd_" + key, help=help, format=fmt or (None if isinstance(step, int) else "%.2f" if step < 0.1 else "%.1f"))


# ---------------------------------------------------------------- sunlight
@st.cache_data(show_spinner="Asking NASA for one year of sunlight ...", max_entries=50)
def nasa(lat, lon, year=2023):
    import requests
    r = requests.get("https://power.larc.nasa.gov/api/temporal/hourly/point", timeout=90, params={
        "parameters": "ALLSKY_SFC_SW_DNI,T2M", "community": "RE", "longitude": f"{lon:.4f}", "latitude": f"{lat:.4f}",
        "start": f"{year}0101", "end": f"{year}1231", "format": "JSON", "time-standard": "UTC"})
    r.raise_for_status()
    return read_nasa(r.json())


def read_nasa(j):
    p = j["properties"]["parameter"]
    k = sorted(p["ALLSKY_SFC_SW_DNI"])
    d, t = (np.array([p[n][i] for i in k], float) for n in ("ALLSKY_SFC_SW_DNI", "T2M"))
    if len(d) < 8760:
        raise ValueError("The file does not hold 8760 hours")
    return np.where(d < 0, 0, d)[:8760], np.where(t < -90, np.nan, t)[:8760]


def sunlight():
    """hourly DNI and air temperature, and the text of the source"""
    if V["source"] == SOURCES_H[0]:
        d, t = E.class_data
        name = "NASA POWER 2023 at 23.57° N, 53.71° E, values rounded for the class"
    elif V["source"] == SOURCES_H[1]:
        try:
            d, t = nasa(round(V["lat"], 2), round(V["lon"], 2))
        except Exception:
            st.error("NASA did not answer. Try again in some minutes, or use the file `nasa_....json` from your Google Drive (notebook 02 saved it).")
            st.stop()
        name = f"NASA POWER 2023 at {V['lat']:.2f}° N, {V['lon']:.2f}° E (power.larc.nasa.gov)"
    else:
        if "pd_upload_data" not in S:
            st.info("Upload the file `nasa_....json` in step 1.")
            st.stop()
        d, t = S["pd_upload_data"]
        name = "NASA POWER, own file " + S["pd_upload_name"]
    raw = d.sum() / 1000
    if V["dni_map"] > 0:
        d = np.minimum(d * V["dni_map"] / raw, 1100)
        name += f", scaled to {V['dni_map']:.0f} kWh/m² (Global Solar Atlas)"
    return d, t, raw, name


# ---------------------------------------------------------------- calculation
@st.cache_resource(show_spinner="Placing the mirrors ...", max_entries=60)
def field(stamp, lat, lon, H, mirror, clean):
    return E.Field(lat, lon, float(H), float(mirror), clean / 100)


@st.cache_data(show_spinner=False, max_entries=8000)
def one_cycle(stamp, kind, **k):
    return E.cycle(kind, **k)


def cycle_args(v):
    return dict(T1=v["T1"], p_low=v["p_low"], p_high=v["p_high"], T4=v["T4"], split=v["split"] / 100, eta_c=v["eta_c"] / 100, eta_t=v["eta_t"] / 100, pinch=v["pinch"], dp=v["dp"] / 100, T_hot=float(v["T_hot"]))


def prices(v):
    return {k: v["pr_" + k] for k in E.PRICES}


def get_field(v, H=None):
    return field(STAMP, round(v["lat"], 3), round(v["lon"], 3), H or v["H"], v["mirror"], v["clean"])


def run(v, kind, dni, T_air, full=False):
    """one plant. Returns numbers instead of arrays with one value"""
    c = one_cycle(STAMP, kind, **cycle_args(v)) if kind else None
    r = E.plants(get_field(v), dni, T_air, v["P"] * 1e6, v["SM"], v["hours"], cyc=c, eta=v["eta"] / 100, T_hot=float(v["T_hot"]), T_cold=float(v["T_cold"]),
                 dni_design=float(v["dni_design"]), prices=prices(v), full=full)
    o = {k: (x[0] if k not in ("parts", "heat", "elec", "level", "size") else x) for k, x in r.items()}
    o["flat"] = {k: float(x) for k, x in E.flat(r, 0, c, float(v["T_hot"]), prices(v)).items()}
    o["parts"] = {k: float(x[0]) for k, x in r["parts"].items()}
    if full:
        o.update({k: r[k][:, 0].astype(float) for k in ("heat", "elec", "level")})
    if c:
        m = v["P"] * 1e6 / c["w"]
        o.update(cycle=c, flow=m, recup=m * c["q_rec"] / 1e6, ua=m * sum(c["ua"]) / 1e6)
    return o


OUT = {"GWh": ("Electricity, GWh per year", 1, "{:.1f}"), "CF": ("Capacity factor", 1, "{:.3f}"), "eta": ("Efficiency of the power block, %", 100, "{:.2f}"), "n": ("Heliostats", 1, "{:,.0f}"),
       "salt": ("Salt, t", 1, "{:,.0f}"), "area": ("Receiver area, m²", 1, "{:,.0f}"), "eta_rec": ("Receiver efficiency", 1, "{:.3f}"), "land": ("Land of the circle, km²", 1, "{:.2f}"),
       "lost": ("Heat not used, %", 1, "{:.1f}"), "T_cold": ("Cold salt, °C", 1, "{:.0f}"), "recup": ("Heat in the recuperators, MW", 1, "{:.0f}"), "ua": ("Size of the recuperators UA, MW/K", 1, "{:.2f}"),
       "flow": ("CO₂ flow, kg/s", 1, "{:.0f}"), "capex": ("Investment, million USD", 1e-6, "{:.0f}"), "LCOE": ("Cost of electricity, USD/MWh", 1, "{:.0f}")}


def solve(vs, dni, T_air, tell=None):
    """many designs. Every v is a full set of values with _kind (cycle) and _tune (values that are optimized at this point: "", "x", "p", "px")"""
    cs, res, groups, last = [], [None] * len(vs), {}, {}
    for i, v in enumerate(vs):
        k, a = v["_kind"], cycle_args(v)
        if not k:
            cs.append(None)
        elif v["_tune"]:
            p0, x0, near = a.pop("p_low"), a.pop("split"), last.get((k, v["_tune"]))       # start at the best point of the neighbour design
            if near:
                p0, x0 = near[0] if "p" in v["_tune"] else p0, near[1] if "x" in v["_tune"] else x0
            cs.append(E.climb(k, v["_tune"], p0, x0, get=lambda k=k, **q: one_cycle(STAMP, k, **q), step=0.5 if near else 1.0, **a))
            last[k, v["_tune"]] = (cs[-1]["p_low"], cs[-1]["split"])
        else:
            cs.append(one_cycle(STAMP, k, **a))
        groups.setdefault((v["H"], v["mirror"], v["clean"], bool(k)), []).append(i)
        if tell and i % 2 == 0:
            tell(0.8 * (i + 1) / len(vs))
    for j, (_, I) in enumerate(groups.items()):
        col = lambda k, I=I: np.array([float(vs[i][k]) for i in I])
        pr = {k: col("pr_" + k) for k in E.PRICES}
        r = E.plants(get_field(vs[I[0]]), dni, T_air, col("P") * 1e6, col("SM"), col("hours"), cyc=[cs[i] for i in I], eta=col("eta") / 100, T_hot=col("T_hot"), T_cold=col("T_cold"), dni_design=col("dni_design"), prices=pr, sun_f=col("sun_pc") / 100)
        for n, i in enumerate(I):
            o = E.flat(r, n, cs[i], float(vs[i]["T_hot"]), {k: q[n] for k, q in pr.items()})
            c_ok = cs[i] is None or cs[i]["ok"]
            res[i] = {k: (float(x) if np.isfinite(x) and (r["ok"][n] or (c_ok and k in Z.CYCLE_ONLY)) else None) for k, x in o.items()}
        if tell:
            tell(0.8 + 0.2 * (j + 1) / len(groups))
    return res


def why_not(v, kind, r):
    if r["ok"]:
        return ""
    if r["n"] >= get_field(v).places() - 1:
        return f"There are not enough places for the mirrors around a tower of {v['H']} m. Make the tower higher, the solar multiple smaller or the plant smaller."
    if kind and not r["cycle"]["ok"]:
        return "This CO₂ cycle does not work with this salt. The turbine inlet must be at least 10 K colder than the hot salt, and the salt must be warmer than the CO₂ at every place of the heater."
    return "This design is not possible."


def nice(x):
    return f"{x:,.0f}" if abs(x) >= 1000 else f"{x:.4g}"


def use_file(j):
    """values of tower_design.json or sco2_cycle.json"""
    if "solar_multiple" in j:
        S["pd_nb2"] = j
        for a, b, fn in (("lat", "lat", float), ("lon", "lon", float), ("P", "power_MW", float), ("eta", "cycle_efficiency", lambda x: 100 * x), ("SM", "solar_multiple", float), ("hours", "storage_h", float),
                         ("H", "tower_m", int), ("mirror", "mirror_m2", int), ("T_hot", "T_hot", int), ("T_cold", "T_cold", int), ("dni_map", "DNI_map_kWh_m2", int), ("country", "country", str), ("why", "why_here", str)):
            if b in j:
                S["pd_" + a] = fn(j[b])
        S["pd_source"] = SOURCES_H[1]
        S["pd_block"] = list(BLOCKS)[0]
    elif "table" in j:
        S["pd_nb3"] = j
        for a, b, f_ in (("T1", "T1_C", 1), ("T4", "T_turbine_C", 1), ("eta_c", "eta_compressor", 100), ("eta_t", "eta_turbine", 100), ("pinch", "pinch_K", 1)):
            if b in j:
                S["pd_" + a] = float(j[b]) * f_


def case_options(c):
    """the choice of graphs that the student made for this case"""
    o = S.setdefault("pd_case_opt", {}).get(c["id"], {})
    return dict(keys=o.get("keys") or c["show"], pair=o.get("pair"), over=o.get("over"), rel=o.get("rel", False))


def save_work():
    """all values and all cases in one file"""
    return json.dumps({"plant_designer_work": 1, "values": {k: S["pd_" + k] for k in DEFAULT}, "cases": S.get("pd_cases", []), "options": S.get("pd_case_opt", {}), "nb2": S.get("pd_nb2"), "nb3": S.get("pd_nb3")}, default=float, ensure_ascii=False)


def open_work(j):
    for k, x in j["values"].items():
        if k in DEFAULT:
            S["pd_" + k] = type(DEFAULT[k])(x)
    S["pd_cases"], S["pd_case_opt"] = j["cases"], j["options"]
    for k in ("nb2", "nb3"):
        if j.get(k):
            S["pd_" + k] = j[k]


def pack(V, kind, r, dni, T_air, src):
    """the ZIP file of step 5"""
    import matplotlib; matplotlib.use("Agg")
    from matplotlib.figure import Figure
    z_, zf = io.BytesIO(), None
    zf = zipfile.ZipFile(z_, "w", zipfile.ZIP_DEFLATED)

    def png(name, draw, size=(6.4, 4.2)):
        f = Figure(figsize=size, layout="constrained"); draw(f); b = io.BytesIO(); f.savefig(b, dpi=200, format="png"); zf.writestr(f"figures/{name}.png", b.getvalue())
    F, n = get_field(V), int(r["n"])

    def f1(f):
        a = f.subplots(); a.scatter(F.X[n:], F.Y[n:], s=1, color="#D5DFE2"); q = a.scatter(F.X[:n], F.Y[:n], c=100 * F.eff_year[:n], s=2, cmap="viridis"); f.colorbar(q, label="field efficiency, mean of the year, %"); a.plot(0, 0, "r^", ms=9); a.set_aspect("equal"); a.set(xlabel="east, m", ylabel="north, m")

    def f2(f):
        a = f.subplots(); a.bar(range(1, 13), [r["elec"][E.MONTH == i].sum() / 1e9 for i in range(12)], color=TEAL); a.set(xlabel="month", ylabel="electricity, GWh"); a.set_xticks(range(1, 13))

    def f3(f):
        for a, d, t in zip(f.subplots(1, 2), (171, 354), ("21 June", "21 December")):
            i = slice(d * 24, d * 24 + 72); x = np.arange(72) + V["lon"] / 15 + .5
            a.fill_between(x, r["heat"][i] / 1e6, color="#E9A820", alpha=.5, label="heat, MW"); a.step(x, r["elec"][i] / 1e6, where="mid", color=TEAL, lw=2, label="electricity, MW"); a.plot(x, 100 * r["level"][i], "--", color=ORANGE, label="tank, %"); a.set(title=t, xlabel="solar time, h"); a.legend(fontsize=7)
    png("mirror_field", f1, (6.4, 5.4)); png("months", f2); png("three_days", f3, (11, 3.8))
    if kind:
        def f4(f):
            a = f.subplots(); a.plot(*E.dome(), color="#B7C4C8", lw=1)
            for _, s, t in E.ts_lines(r["cycle"]): a.plot(s, t, color=TEAL, lw=2)
            for q in E.table(r["cycle"]): a.annotate("" if q["state"] in ("3a", "3b") else q["state"], (q["s, kJ/(kg K)"], q["T, °C"]), fontsize=12, fontweight="bold"); a.plot(q["s, kJ/(kg K)"], q["T, °C"], "o", color=INK, ms=4)
            a.set(xlabel="entropy, kJ/(kg K)", ylabel="temperature, °C")
        png("Ts_diagram", f4)
    op = S.get("pd_opt")
    if op and op["ok"] and op["g"] != "eta":
        def f6(f):
            A = op["v"].reshape(op["shape"])[op["Hs"].index(op["best"]["H"])]; a = f.subplots(); less = op["g"] != "GWh_per_1000"
            q = a.contourf(op["hrs"], op["sm"], np.minimum(A, 1.6 * np.nanmin(op["v"])) if less else A, 16, cmap="viridis_r" if less else "viridis"); f.colorbar(q, label="USD/MWh" if less else "GWh per 1000 mirrors"); a.plot(op["best"]["hours"], op["best"]["SM"], "*", ms=16, color=ORANGE); a.set(xlabel="storage, h", ylabel="solar multiple", title=f"tower {op['best']['H']} m")
        png("optimization", f6)
    elif op and op["ok"]:
        def f7(f):
            g = op["grid"]; e = 100 * np.array(g["eta"]); e[e < 0] = np.nan; a = f.subplots()
            if len(g["x"]) == 1: a.plot(g["p"], e[0], "o-", color=TEAL); a.set_ylabel("efficiency, %")
            else: q = a.contourf(g["p"], 100 * np.array(g["x"]), e, 16); f.colorbar(q, label="efficiency, %"); a.plot(op["best"]["p_low"], op["best"]["split"], "*", ms=16, color=ORANGE); a.set_ylabel("split, %")
            a.set_xlabel("low pressure, bar")
        png("optimization", f7)
    used = Z.used_inputs(V, kind)
    x_ = io.BytesIO()
    with pd.ExcelWriter(x_, engine="xlsxwriter") as w:
        head = w.book.add_format(dict(bold=True, bg_color="#1F6F78", font_color="white", text_wrap=True, valign="top"))

        def sheet(name, rows):
            d = pd.DataFrame(rows); d.to_excel(w, sheet_name=name, index=False); s = w.sheets[name]
            for i, q in enumerate(d.columns):
                s.write(0, i, q, head); s.set_column(i, i, min(60, max(12, 2 + max([len(str(q)) // 2] + [len(str(t)) for t in d[q].head(40)]))) if d[q].dtype == object else 15)
            s.freeze_panes(1, 0)
        sheet("Results", [{"Result": Z.name(k), "Value": float(f"{x:.6g}")} for k, x in r["flat"].items() if k in Z.OUT] + [{"Result": "Note", "Value": NOTE}, {"Result": "Sunlight", "Value": src}, {"Result": "Made with", "Value": "MEC 526 Plant designer, Dr. Muhammad Saeed, saeed.aarib@gmail.com"}])
        sheet("Inputs", [{"Input": Z.INPUT[k][0], "Value": V[k], "Unit": Z.INPUT[k][1]} for k in used])
        sheet("Months", [{"Month": i + 1, "DNI, kWh/m²": round(dni[E.MONTH == i].sum() / 1000, 1), "Electricity, GWh": round(r["elec"][E.MONTH == i].sum() / 1e9, 2)} for i in range(12)])
        if kind:
            sheet("CO2 states", [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in q.items()} for q in E.table(r["cycle"])])
        if op and op["ok"]:
            sheet("Optimization", [{"Value": "Goal", "Now": "", "Best": op["name"]}, {"Value": "Power block", "Now": "", "Best": op["block"]}] + [{"Value": q[""], "Now": q["Now"], "Best": q["Best"]} for q in op.get("table", [])])
        sheet("Investment", [{"Part": k, "Million USD": round(v / 1e6, 2)} for k, v in r["parts"].items()] )
        sheet("Prices", [{"Price": Z.PRICE[k], "Value": v} for k, v in prices(V).items()] + [{"Price": "Source of changed prices", "Value": V["price_source"] or "start values of the app"}])
    zf.writestr("plant_design.xlsx", x_.getvalue())
    zf.writestr("hours.csv", pd.DataFrame({"hour_UTC": np.arange(8760), "DNI_W_m2": dni.round(1), "T_air_C": T_air, "heat_MW": (r["heat"] / 1e6).round(2), "electricity_MW": (r["elec"] / 1e6).round(2), "tank_percent": (100 * r["level"]).round(1)}).to_csv(index=False))
    out = {"name": S.get("pd_name", "design_1"), "country": V["country"], "inputs": {k: V[k] for k in used}, "results": {k: float(f"{x:.6g}") for k, x in r["flat"].items() if k in Z.OUT}, "units": {k: Z.name(k) for k in r["flat"] if k in Z.OUT}, "why": V["why"], "sunlight": src, "note": NOTE}
    if op and op["ok"]:
        out["optimization"] = {"goal": op["name"], "best": {k: round(float(v), 3) for k, v in op["best"].items()}, "smallest_capacity_factor_percent": op["cf_min"], "largest_land_km2": op["land_max"]}
    zf.writestr("plant_design.json", json.dumps(out, indent=1, ensure_ascii=False))
    for i, c in enumerate(S.get("pd_cases", []), 1):
        Z.add_case(zf, c, case_options(c), S.get("pd_style", Z.STYLE), f"cases/{i:02d}_{Z.slug(c['name'])}/")
    zf.close()
    return z_.getvalue()


# ---------------------------------------------------------------- only for the lecturer: sample and check
def load_sample():
    """one complete example: values, notebook results, a study and an optimization"""
    for k, v in DEFAULT.items():
        S["pd_" + k] = v
    for n in ("tower_design.json", "sco2_cycle.json"):
        use_file(json.loads(files[n]))
    S.update(pd_source=SOURCES_H[0], pd_block=list(BLOCKS)[2], pd_p_low=100.0, pd_split=30.0, pd_agree=True, pd_step=STEPS[0], pd_price_source="Start values of the app (sample)")
    for k in ("pd_cases", "pd_case_opt", "pd_opt", "pd_zip", "pd_kit"):
        S.pop(k, None)
    S["pd_auto3"] = True
    S["pd_auto4"] = {"pd_goal_recompression": "Lowest cost: field, tank and tower"}
    S["pd_sample_on"] = True


def check_all():
    """tests every part with values that are known from the notebooks and from CycleForge"""
    d, t = E.class_data
    v = {**DEFAULT, "H": 180, "sun_pc": 100.0}
    full = np.minimum(d * 2015 / (d.sum() / 1000), 1100)
    F = [field(STAMP, 23.57, 53.71, h, 100, 95) for h in range(140, 261, 20)]
    base, rows = dict(T1=45.0, p_high=250.0, T4=550.0, eta_c=0.85, eta_t=0.90, pinch=10.0, T_hot=565.0), []

    def test(step, what, known, source, fn, unit="", tol=0.005):
        t0 = time.time()
        try:
            got = fn()
            ok = abs(got / known - 1) <= tol
            txt = f"{nice(got)} {unit}"
        except Exception as ex:
            ok, txt = False, f"{type(ex).__name__}: {str(ex)[:90]}"
        rows.append({"Step": step, "Test": what, "Expected": f"{nice(known)} {unit}", "App": txt, "Result": "✅ OK" if ok else "❌ look here", "Expected value from": source, "s": round(time.time() - t0, 1)})
    p = lambda **k: run({**v, **k}, None, d, t)
    test("1", "Mirrors of the class example", 6301, "notebook 02", lambda: float(p()["n"]))
    test("1", "Salt", 10790, "notebook 02", lambda: float(p()["salt"]), "t")
    test("1", "Electricity of one year", 193, "notebook 02", lambda: float(p()["GWh"]), "GWh")
    test("1", "NASA answers: DNI of 2023", d.sum() / 1000, "saved NASA hours", lambda: nasa(23.57, 53.71)[0].sum() / 1000, "kWh/m²", 0.01)
    test("2", "Simple cycle, 90 bar", 36.4, "CycleForge", lambda: 100 * E.cycle("simple", p_low=90.0, **base)["eta"], "%", 0.01)
    test("2", "Recompression, 100 bar, split 30 %", 40.8, "CycleForge", lambda: 100 * E.cycle("recompression", p_low=100.0, split=0.3, **base)["eta"], "%", 0.01)
    test("3", "Study: efficiency, pinch 40 K", 34.03, "saved run of the app", lambda: 100 * E.cycle("recompression", p_low=100.0, split=0.3, **{**base, "pinch": 40.0})["eta"], "%")
    v2 = {**v, "p_low": 100.0, "_tune": "", "_kind": "recompression"}
    test("3", "15 designs at once: electricity of the last one", 193, "notebook 02", lambda: solve([{**v2, "_kind": None, "SM": q} for q in np.linspace(1, 2.4, 15)], d, t)[-1]["GWh"], "GWh")
    test("3", "Exergy: parts and work give the input", 100, "first and second law", lambda: (lambda q: 100 * (q["ex_loss"] + 50) / (50 / (q["ex"] / 100)))(solve([v2], d, t)[0]), "%", 1e-6)
    test("4", "Highest efficiency", 41.18, "notebook 03", lambda: 100 * E.best_cycle("recompression", **base)[0]["eta"], "%")
    test("4", "Cost for SM 3.5 and 15 h", 112.9, "notebook 02", lambda: float(E.plants(F[2], full, t, 50e6, 3.5, 15)["LCOE"][0]), "USD/MWh")

    def lowest():
        r, b, *_ = E.best_plant("LCOE", F, d, t, 50e6)
        return float(r["LCOE"][b])
    test("4", "Lowest cost, 140 to 260 m", 133.7, "saved run of the app", lowest, "USD/MWh")

    def zipped():
        w = {**v, "block": list(BLOCKS)[2], "p_low": 100.0}
        return float(len(zipfile.ZipFile(io.BytesIO(pack(w, "recompression", run(w, "recompression", d, t, full=True), d, t, "class example"))).namelist()) >= 7)
    test("5", "ZIP with Excel, figures, hours and JSON", 1, "all files inside", zipped)
    return rows


# ---------------------------------------------------------------- step 3: parametric studies
KINDS_ = ["Curves", "Map of two values", "Compare power blocks", "What matters most", "Uncertainty of the cost", "Where energy is lost", "Standard set for an article"]
RANGES = {"mirror": ("Mirrors", -25.0, 25.0), "receiver": ("Receiver", -30.0, 30.0), "tower": ("Tower", -30.0, 30.0), "salt_t": ("Salt and tanks", -25.0, 25.0), "block_f": ("Power block", -20.0, 20.0), "heater_UA": ("Salt to CO₂ heater", -50.0, 100.0),
          "bop": ("Other equipment", -25.0, 25.0), "om_fixed": ("Operation", -25.0, 25.0), "interest": ("Interest", -30.0, 30.0), "sun": ("Sunlight of the year", -8.0, 8.0)}


def allowed(kd):
    """values that can change with this power block"""
    return {k: x for k, x in Z.X.items() if x[5] == 0 or (x[5] == -1 and kd is None) or (x[5] == 1 and kd) or (x[5] == 2 and kd == "recompression")}


def moved(v, ch):
    """one design with changed values. The turbine inlet and the hot salt move together"""
    w = {**v, **ch}
    if w["_kind"]:
        if "T_hot" in ch and "T4" not in ch:
            w["T4"] = min(735.0, w["T_hot"] - max(10.0, v["T_hot"] - v["T4"]))
        if "T4" in ch and "T_hot" not in ch:
            w["T_hot"] = w["T4"] + max(10.0, v["T_hot"] - v["T4"])
    return w


def tune_text(kd, tune):
    return {"": "", "x": "The split is the best one at each point. ", "p": "The low pressure is the best one at each point. ", "px": "Low pressure and split are the best ones at each point. " if kd == "recompression" else "The low pressure is the best one at each point. "}[tune]


def condition(v, kd, skip, tune, dni):
    """the values that stay, for the caption"""
    T = [("P", "{:g} MW"), ("SM", "solar multiple {:g}"), ("hours", "storage {:g} h"), ("H", "tower {:g} m"), ("T_hot", "hot salt {:g} °C")]
    T += [("eta", "efficiency of the power block {:g} %")] if not kd else [("T1", "compressor inlet {:g} °C"), ("T4", "turbine inlet {:g} °C"), ("p_low", "low pressure {:g} bar"), ("p_high", "high pressure {:g} bar"), ("split", "split {:g} %"), ("pinch", "pinch {:g} K")]
    skip = set(skip) | ({"p_low"} if "p" in tune else set()) | ({"split"} if "x" in tune or kd == "simple" else set())
    return (f"{Z.SHORT[kd]}: " if kd != "all" else "") + ", ".join(t.format(v[k]) for k, t in T if k not in skip) + f". Sunlight {dni.sum() / 1000:.0f} kWh/m² per year. " + tune_text(kd, tune) + "Own calculation with the MEC 526 Plant designer, design point."


def add_case(c):
    C = S.setdefault("pd_cases", [])
    c["id"] = f"c{int(time.time() * 1000)}{len(C)}"
    C.append(c)
    del C[:-30]
    S["pd_open"] = c["id"]


def common_parts(kd, src):
    return dict(inputs={k: V[k] for k in Z.used_inputs(V, kd)}, prices=prices(V), src=src, block=Z.SHORT.get(kd, "all power blocks"))


def group_label(y):
    n, _, u = Z.X[y][0].partition(", ")
    return f"{n} {{}}" + (f" {u}" if u else "")


def study_curves(x, pts, y, ys, tune, show, dni, T_air, src, tell, title=None, kd="now"):
    kd = kind if kd == "now" else kd
    b = {**V, "_kind": kd, "_tune": tune}
    G = ys or [None]
    vs = [moved(b, {x: float(p), **({y: float(q)} if q is not None else {})}) for q in G for p in pts]
    R = solve(vs + [b], dni, T_air, tell)
    rows = [{"_x": float(p), "_g": q, **R[i * len(pts) + j]} for i, q in enumerate(G) for j, p in enumerate(pts)]
    add_case(dict(type="curves", name=title or f"{Z.X[x][0].split(',')[0]}" + (f" and {Z.low(Z.X[y][0].split(',')[0])}" if ys else ""), x=x, y=y if ys else None, xname=Z.X[x][0], gname=Z.X[y][0] if ys else "", glabel=group_label(y) if ys else "{}", groups=ys or None, rows=rows, base=R[-1],
                  show=show, cond=condition(V, kd, {x, y} | ({"T_hot"} if "T4" in (x, y) else {"T4"} if "T_hot" in (x, y) else set()), tune, dni), **common_parts(kd, src)))


def study_blocks(x, pts, show, dni, T_air, src, tell, title=None):
    K = [None, "simple", "recompression"] if Z.X[x][5] == 0 else ["simple", "recompression"]
    tune = {None: "", "simple": "" if x == "p_low" else "p", "recompression": "x" if x == "p_low" else "px"}
    vs = [moved({**V, "_kind": k, "_tune": tune[k]}, {x: float(p)}) for k in K for p in pts]
    R = solve(vs, dni, T_air, tell)
    rows = [{"_x": float(p), "_g": Z.SHORT[k], **R[i * len(pts) + j]} for i, k in enumerate(K) for j, p in enumerate(pts)]
    c = condition(V, "all", {x, "p_low", "split"}, "", dni) if False else ", ".join(t.format(V[k]) for k, t in (("P", "{:g} MW"), ("SM", "solar multiple {:g}"), ("hours", "storage {:g} h"), ("H", "tower {:g} m"), ("T1", "compressor inlet {:g} °C"), ("T4", "turbine inlet {:g} °C"), ("p_high", "high pressure {:g} bar"), ("pinch", "pinch {:g} K")) if k != x)
    c = c[0].upper() + c[1:] + f". Fixed block: {V['eta']:g} %. Each CO₂ cycle has its best low pressure and split at each point. Sunlight {dni.sum() / 1000:.0f} kWh/m² per year. Own calculation with the MEC 526 Plant designer, design point."
    inp = common_parts("recompression", src); inp["block"] = "all power blocks"; inp["inputs"] = {**inp["inputs"], "block": "all three", "eta": V["eta"]}
    add_case(dict(type="blocks", name=title or f"Power blocks: {Z.low(Z.X[x][0].split(',')[0])}", x=x, xname=Z.X[x][0], gname="Power block", glabel="{}", groups=[Z.SHORT[k] for k in K], rows=rows, base={}, show=show, cond=c, **inp))


def study_map(x, xs, y, ys, tune, show, dni, T_air, src, tell, title=None):
    b = {**V, "_kind": kind, "_tune": tune}
    vs = [moved(b, {x: float(p), y: float(q)}) for q in ys for p in xs]
    R = solve(vs, dni, T_air, tell)
    add_case(dict(type="map", name=title or f"Map: {Z.low(Z.X[x][0].split(',')[0])} and {Z.low(Z.X[y][0].split(',')[0])}", x=x, y=y, xname=Z.X[x][0], yname=Z.X[y][0], xs=[float(q) for q in xs], ys=[float(q) for q in ys], now=[float(V[x]), float(V[y])],
                  rows=[{"_x": float(p), "_g": float(q), **R[j * len(xs) + i]} for j, q in enumerate(ys) for i, p in enumerate(xs)], show=show, cond=condition(V, kind, {x, y} | ({"T_hot"} if "T4" in (x, y) else {"T4"} if "T_hot" in (x, y) else set()), tune, dni), **common_parts(kind, src)))


def sens_default():
    main = {"SM", "hours", "H", "clean", "sun_pc", "dni_design", "eta", "T1", "p_high", "T4", "pinch", "dp", "eta_c", "eta_t", "pr_mirror", "pr_interest", "pr_heater_UA"}
    return [{"Use": k in main, "Value": x[0], "Now": float(V[k]), "Smaller": round(max(x[1], V[k] - x[6]), 3), "Larger": round(min(x[2], V[k] + x[6]), 3), "_k": k} for k, x in allowed(kind).items()]


def study_sens(T, tune, show, dni, T_air, src, tell, title=None):
    b = {**V, "_kind": kind, "_tune": tune}
    R = solve([b] + [moved(b, {t["_k"]: float(q)}) for t in T for q in (t["Smaller"], t["Larger"])], dni, T_air, tell)
    add_case(dict(type="sens", name=title or "What matters most", rows=[{"key": t["_k"], "v": t["Now"], "vlo": float(t["Smaller"]), "vhi": float(t["Larger"]), "lo": R[1 + 2 * i], "hi": R[2 + 2 * i]} for i, t in enumerate(T)], base=R[0], show=show, cond=condition(V, kind, set(), tune, dni), **common_parts(kind, src)))


def study_unc(ranges, dni, T_air, src, title=None):
    c = one_cycle(STAMP, kind, **cycle_args(V)) if kind else None
    f = np.array([0.8, 0.9, 1.0, 1.1, 1.2])
    r = E.plants(get_field(V), dni, T_air, V["P"] * 1e6, V["SM"], V["hours"], cyc=c, eta=V["eta"] / 100, T_hot=float(V["T_hot"]), T_cold=float(V["T_cold"]), dni_design=float(V["dni_design"]), prices=prices(V), sun_f=f)
    L, share = E.lcoe_spread(r, 2, ranges, prices(V), sun=(f, r["size"]["MWh"]))
    add_case(dict(type="unc", name=title or "Uncertainty of the cost", LCOE=[float(f"{q:.5g}") for q in L], share=share, base=float(r["LCOE"][2]), ranges={k: list(q) for k, q in ranges.items()}, names={k: RANGES[k][0] for k in ranges}, show=[], cond=condition(V, kind, set(), "", dni), **common_parts(kind, src)))


def study_loss(dni, T_air, src, title=None):
    Y = []
    for k in (("simple", "recompression") if kind else ()):
        a = cycle_args(V); c = E.climb(k, "p" if k == "simple" else "px", a.pop("p_low"), a.pop("split"), get=lambda k=k, **q: one_cycle(STAMP, k, **q), **a) if k != kind else one_cycle(STAMP, k, **cycle_args(V))
        m = V["P"] * 1e6 / c["w"]; e, d = E.exergy(c, float(V["T_hot"]))
        fl = lambda q: [round(float(z), 3) for z in q]
        Y.append(dict(name=Z.SHORT[k] + f", {c['p_low']:.0f} bar" + (f", split {100 * c['split']:.0f} %" if k != "simple" else ""), ex_eff=float(100 * c["w"] / e), ex={n.replace("main compressor", "main compressor").replace("compressor", "main compressor") if n == "compressor" else n: float(m * q / 1e6) for n, q in d.items()},
                      tq={n: dict(z=fl(q[0]), hot=fl(q[1]), cold=fl(q[2]), MW=float(m * q[3] / 1e6)) for n, q in E.tq(c, float(V["T_hot"])).items()}, ts=[[fl(q[1]), fl(q[2])] for q in E.ts_lines(c)]))
    c = one_cycle(STAMP, kind, **cycle_args(V)) if kind else None
    r = E.plants(get_field(V), dni, T_air, V["P"] * 1e6, V["SM"], V["hours"], cyc=c, eta=V["eta"] / 100, T_hot=float(V["T_hot"]), T_cold=float(V["T_cold"]), dni_design=float(V["dni_design"]))
    g = lambda k: float(r["year_" + k][0])
    chain = [["sunlight on mirrors", g("sun")], ["field losses", g("sun") - g("light")], ["receiver losses", g("light") - g("heat")], ["tank full", g("lost")], ["heat to the air", g("heat") - g("lost") - float(r["GWh"][0])], ["electricity", float(r["GWh"][0])]]
    add_case(dict(type="loss", name=title or "Where energy is lost", cycles=Y, chain=chain, dome=[[float(q) for q in w] for w in E.dome()], show=[], cond=condition(V, kind, set(), "", dni), **common_parts(kind, src)))


def article_sets():
    """ready studies around the present design: name, function"""
    A, lin = {}, np.linspace
    tn = "px" if kind == "recompression" else "p"
    now = one_cycle(STAMP, kind, **cycle_args(V)) if kind else None
    r0 = E.plants(get_field(V), np.zeros(8760), np.zeros(8760), V["P"] * 1e6, V["SM"], V["hours"], cyc=now, eta=V["eta"] / 100, T_hot=float(V["T_hot"]), T_cold=float(V["T_cold"]), dni_design=float(V["dni_design"]))
    more = float(get_field(V).cum_noon[-2] * V["mirror"] * V["dni_design"] / r0["light"][0])                       # how much larger the field can get around this tower
    sm_max, p_max = np.clip(np.floor(V["SM"] * more * 20) / 20, 1.5, 5.0), np.clip(np.floor(V["P"] * more * .93), 10, 100)
    around = lambda k, d, lo, hi: sorted({float(np.clip(V[k] + q, lo, hi)) for q in d})
    if kind:
        A["Low pressure for three inlet temperatures"] = lambda *a, t: study_curves("p_low", lin(76, 126, 11), "T1", around("T1", (-10, 0, 10), 32, 60), "x" if kind == "recompression" else "", ["eta", "ex", "ua", "rho1"], *a, title=t)
        A["High pressure for three turbine inlets"] = lambda *a, t: study_curves("p_high", lin(180, 310, 9), "T4", around("T4", (-50, 0, 30), 400, 735), tn, ["eta", "w", "flow", "LCOE"], *a, title=t)
        if kind == "recompression":
            A["Split for three low pressures"] = lambda *a, t: study_curves("split", lin(10, 46, 10), "p_low", around("p_low", (-15, 0, 15), 76, 128), "", ["eta", "ua_cold", "ua_hot", "ex_loss"], *a, title=t)
        A["Pinch: efficiency against size and cost"] = lambda *a, t: study_curves("pinch", [5, 7, 10, 14, 18, 24, 30, 40], None, None, tn, ["eta", "ua", "recup_MUSD", "LCOE"], *a, title=t)
        A["Hot days: three power blocks"] = lambda *a, t: study_blocks("T1", lin(32, 58, 9), ["eta", "salt", "n", "LCOE"], *a, title=t)
    A["Map of solar multiple and storage"] = lambda *a, t: study_map("hours", lin(0, 18, 13), "SM", lin(1, sm_max, 13), "", ["LCOE", "CF", "lost", "capex"], *a, title=t)
    A["Tower height for three solar multiples"] = lambda *a, t: study_curves("H", lin(120, 280, 9), "SM", around("SM", (-.6, 0, .6), 1, 6), "", ["LCOE", "field_year", "n", "capex"], *a, title=t)
    A["Size of the plant"] = lambda *a, t: study_blocks("P", lin(max(5, .15 * p_max), p_max, 8).round(), ["LCOE", "usd_kW", "m2_kW", "GWh"], *a, title=t)
    A["What matters most"] = lambda *a, t: study_sens([q for q in sens_default() if q["Use"]], "", ["LCOE", "GWh"] + (["eta"] if kind else []), *a, title=t)
    A["Uncertainty of the cost"] = lambda d, T, s, tell, t: study_unc(unc_default(), d, T, s, title=t)
    A["Where energy is lost"] = lambda d, T, s, tell, t: study_loss(d, T, s, title=t)
    return A


def unc_default():
    return {k: ((-40.0, 48.0) if k == "block_f" and kind else q[1:]) for k, q in RANGES.items() if kind or k != "heater_UA"}


def outs(kd):
    return [k for k in Z.OUT if kd or k not in Z.FIXED_NO]


def out_name(k):
    return f"{Z.OUT[k][1]}: {Z.OUT[k][0]}"


@st.cache_data(show_spinner=False, max_entries=300)
def picture(case_id, n, pid, opt, sty, _c, _p):
    return Z.render(_c, _p, _p_style(sty), "PNG", 200)


def _p_style(t):
    return json.loads(t)


def step3():
    st.markdown("Change one or more values and see what happens to the whole plant. For every point the app sizes everything again: mirrors, receiver, tank and heat exchangers. **Every run becomes a case** in the list below, with its own graphs and download buttons.")
    kd = st.segmented_control("Kind of study", KINDS_, default=KINDS_[0], key="pd_kind_study") or KINDS_[0]
    XX = allowed(kind); nm = lambda k: XX[k][0] if k in XX else "none"
    if kind is None:
        st.info("The plant has a power block with a fixed efficiency. Choose a CO₂ cycle in step 1 or 2 to study its values too.")
    TUNES = {"nothing, all other values stay": ""} if not kind else {"the low pressure": "p", "nothing, all other values stay": ""} if kind == "simple" else {"the split": "x", "the low pressure and the split": "px", "nothing, all other values stay": ""}
    job = None

    def rng(k, tag, n0, nmax, c):
        S.setdefault(f"pd_lo_{tag}{k}", XX[k][3]); S.setdefault(f"pd_hi_{tag}{k}", XX[k][4])
        lo = c[0].number_input("from", XX[k][1], XX[k][2], key=f"pd_lo_{tag}{k}"); hi = c[1].number_input("to", XX[k][1], XX[k][2], key=f"pd_hi_{tag}{k}"); n = c[2].number_input("points", 3, nmax, n0, key=f"pd_n_{tag}")
        if hi <= lo:
            st.error("The first value must be smaller than the last value."); st.stop()
        return np.linspace(lo, hi, int(n))

    def tuner(*ch):
        T = {t: q for t, q in ((t, "".join(z for z in q if not ((z == "p" and "p_low" in ch) or (z == "x" and "split" in ch)))) for t, q in TUNES.items()) if q or t.startswith("nothing")}
        T = {t: q for i, (t, q) in enumerate(T.items()) if q not in list(T.values())[:i]} or {"nothing, all other values stay": ""}
        names_ = {"": "nothing, all other values stay", "x": "the split", "p": "the low pressure", "px": "the low pressure and the split"}
        o = list(dict.fromkeys(T.values()))
        return st.selectbox("Search the best value at each point for", o, format_func=names_.get, key=f"pd_tune_{kind}_{'_'.join(o)}", help="A fair comparison: when the inlet gets hotter, another split is the best one.") if kind else ""
    if kd == KINDS_[0]:
        c = st.columns([2, 1, 1, 1]); x = c[0].selectbox("Value to change", list(XX), format_func=nm, key=f"pd_x_{kind}", index=list(XX).index("pinch" if kind else "SM")); pts = rng(x, "", 9, 25, c[1:])
        c = st.columns([2, 3]); y = c[0].selectbox("Second value (more curves)", ["none"] + [k for k in XX if k != x], format_func=nm, key=f"pd_y_{kind}")
        ys = c[1].text_input("Values of the second value, up to 6, with a space between them", key=f"pd_ys_{y}", placeholder="for example 5 10 15", disabled=y == "none")
        tune = tuner(x, y)
        ys_ = []
        if y != "none":
            try:
                ys_ = [float(q) for q in ys.replace(",", " ").split()][:6]
            except ValueError:
                ys_ = [None]
            if ys and any(q is None or not XX[y][1] <= q <= XX[y][2] for q in ys_):
                st.error(f"{nm(y)}: write numbers between {XX[y][1]:g} and {XX[y][2]:g}."); st.stop()
        show = ["eta", "ua", "salt", "LCOE"] if XX[x][5] > 0 else ["GWh", "LCOE", "n", "capex"]
        if st.button("Run the study", type="primary", disabled=y != "none" and not ys_):
            job = lambda *a: study_curves(x, pts, None if y == "none" else y, ys_ or None, tune, show, *a)
    elif kd == KINDS_[1]:
        c = st.columns([2, 1, 1, 1]); x = c[0].selectbox("Value on the horizontal axis", list(XX), format_func=nm, key=f"pd_mx_{kind}", index=list(XX).index("hours")); xs = rng(x, "mx", 11, 21, c[1:])
        c = st.columns([2, 1, 1, 1]); Y = [k for k in XX if k != x]; y = c[0].selectbox("Value on the vertical axis", Y, format_func=nm, key=f"pd_my_{kind}", index=0); ys = rng(y, "my", 11, 21, c[1:])
        tune = tuner(x, y)
        st.caption(f"{len(xs) * len(ys)} plants. A search at each point makes it slower.")
        if st.button("Run the study", type="primary"):
            job = lambda *a: study_map(x, xs, y, ys, tune, ["LCOE", "CF"] if not (XX[x][5] > 0 and XX[y][5] > 0) else ["eta", "ex"], *a)
    elif kd == KINDS_[2]:
        st.markdown("The same plant with a fixed power block, a simple CO₂ cycle and a recompression cycle. Each CO₂ cycle gets its best low pressure and split at each point, so the comparison is fair.")
        XX = {k: q for k, q in Z.X.items() if q[5] in (0, 1)}
        c = st.columns([2, 1, 1, 1]); x = c[0].selectbox("Value to change", list(XX), format_func=nm, key="pd_bx", index=list(XX).index("T1")); pts = rng(x, "b", 8, 15, c[1:])
        if XX[x][5]:
            st.caption("The fixed block does not depend on this value, so only the two CO₂ cycles are drawn.")
        if st.button("Run the study", type="primary"):
            job = lambda *a: study_blocks(x, pts, ["eta", "salt", "n", "LCOE"], *a)
    elif kd == KINDS_[3]:
        st.markdown("Each value goes a little down and a little up, one at a time. The longest bars show what you must know well. **Set realistic limits for your place:** they decide the length of the bars.")
        T = sens_default()
        t = st.data_editor(pd.DataFrame(T).drop(columns="_k"), hide_index=True, width="stretch", disabled=["Value", "Now"], key=f"pd_sens_{kind}_" + str(hash(json.dumps([V[q["_k"]] for q in T]))), height=350)
        tune = tuner()
        use = [{**q, **dict(zip(("Use", "Smaller", "Larger"), (u, float(np.clip(a, *Z.X[q["_k"]][1:3])), float(np.clip(b, *Z.X[q["_k"]][1:3])))))} for q, u, a, b in zip(T, t["Use"], t["Smaller"], t["Larger"]) if u and a == a and b == b]
        if st.button("Run the study", type="primary", disabled=not use):
            job = lambda *a: study_sens(use, tune, ["LCOE", "GWh"] + (["eta"] if kind else []), *a)
    elif kd == KINDS_[4]:
        st.markdown("4 000 random cases: every price and the sunlight get a random value inside your range. The result is not one cost but a range: P10, P50 and P90.")
        D = unc_default()
        t = st.data_editor(pd.DataFrame([{"Use": True, "Uncertain value": RANGES[k][0], "Lowest, %": a, "Highest, %": b} for k, (a, b) in D.items()]), hide_index=True, width="stretch", disabled=["Uncertain value"], key=f"pd_unc_{kind}")
        st.caption("The CO₂ machines have −40 % to +48 % from Weiland, Lance and Pidaparti (2019). All other ranges are teaching values without a source: replace them and name your source." if kind else "These ranges are teaching values without a source: replace them and name your source.")
        rg = {k: (float(np.clip(a, -90, 0)), float(np.clip(b, 0, 300))) for k, u, a, b in zip(D, t["Use"], t["Lowest, %"], t["Highest, %"]) if u and a == a and b == b}
        if st.button("Run the study", type="primary", disabled=not rg):
            job = lambda d, T, s_, tell: study_unc(rg, d, T, s_)
    elif kd == KINDS_[5]:
        st.markdown("Two views of the present design. **Energy of the year:** from the sunlight on the mirrors to the electricity. **Exergy:** which part of the cycle destroys useful energy, with the temperatures inside the heat exchangers. The other CO₂ cycle is drawn at its best point for comparison.")
        if st.button("Run the study", type="primary"):
            job = lambda d, T, s_, tell: study_loss(d, T, s_)
    A = article_sets()
    if kd == KINDS_[6]:
        st.markdown("Ready studies around **your** present design, as many articles on solar towers show them. Run them, then keep the ones that answer your research question. **An article with all of them has no focus.**")
        pick = st.multiselect("Studies", list(A), default=list(A), key=f"pd_set_{kind}")
        if st.button("Run all chosen studies", type="primary", disabled=not pick):
            S["pd_auto3"] = pick
    auto = S.pop("pd_auto3", None)
    if auto:
        auto = list(A) if auto is True else [q for q in auto if q in A]
    if job or auto:
        dni, T_air, raw, src = sunlight(); bar = st.progress(0.0, "Calculating ...")
        try:
            if job:
                job(dni, T_air, src, lambda p: bar.progress(min(1.0, float(p)), "Calculating ..."))
            else:
                first = len(S.get("pd_cases", []))
                for i, q in enumerate(auto):
                    A[q](dni, T_air, src, lambda p, i=i, q=q: bar.progress(min(1.0, (i + min(1.0, float(p))) / len(auto)), f"{i + 1} of {len(auto)}: {q} ..."), t=q)
                S["pd_open"] = S["pd_cases"][max(0, len(S["pd_cases"]) - len(auto))]["id"]
        except (ValueError, ZeroDivisionError) as ex:
            st.error(f"This study cannot be calculated. Make the range smaller. ({str(ex)[:120]})")
        bar.empty()
    C = S.get("pd_cases", [])
    if not C:
        st.caption("No cases yet."); return
    st.divider(); st.subheader(f"My cases ({len(C)})")
    ids = [c["id"] for c in C]
    if S.get("pd_open") not in ids:
        S["pd_open"] = ids[-1]
    a, b, d = st.columns([5, 1, 1], vertical_alignment="bottom")
    cid = a.selectbox("Open a case", ids, format_func=lambda q: f"{ids.index(q) + 1}. {C[ids.index(q)]['name']}  ·  {C[ids.index(q)]['block']}", key="pd_open")
    c = C[ids.index(cid)]

    def kill():
        S["pd_cases"] = [q for q in C if q["id"] != cid]

    def kill_all():
        S["pd_cases"] = []
    b.button("Delete it", on_click=kill, width="stretch"); d.button("Delete all", on_click=kill_all, width="stretch")
    with st.expander("Style of the pictures (for all cases)"):
        sty = {**Z.STYLE, **S.get("pd_style", {})}; q = st.columns(5)
        W = {90: "90 mm, one column", 140: "140 mm", 190: "190 mm, two columns"}
        sty["width"] = q[0].selectbox("Width", list(W), format_func=W.get, index=list(W).index(sty["width"])); sty["font"] = q[1].selectbox("Letters, pt", [7, 8, 9, 10, 12], index=[7, 8, 9, 10, 12].index(sty["font"])); sty["fmt"] = q[2].selectbox("File", list(Z.FORMATS), index=list(Z.FORMATS).index(sty["fmt"]))
        sty["dpi"] = q[3].selectbox("Points per inch", [300, 600], index=[300, 600].index(sty["dpi"])); sty["color"] = q[4].selectbox("Colours", [True, False], format_func={True: "colour", False: "black and white"}.get, index=int(not sty["color"]))
        sty["grid"] = q[4].checkbox("Grid", sty["grid"]); S["pd_style"] = sty
        st.caption("Look into the guide for authors of your journal. PDF and SVG stay sharp at every size. For PNG and TIFF many journals ask for 300 to 600 points per inch.")
    c["name"] = st.text_input("Name of the case", c["name"], key=f"pd_nm_{cid}")
    opt = S.setdefault("pd_case_opt", {}).setdefault(cid, {})
    if c["type"] in ("curves", "blocks", "map", "sens"):
        have = [k for k in Z.OUT if any(r.get(k) is not None for r in (c["rows"] if c["type"] != "sens" else [c["base"]]))]
        opt["keys"] = st.multiselect("Graphs: choose as many results as you like", have, default=[k for k in opt.get("keys", c["show"]) if k in have], format_func=out_name, key=f"pd_keys_{cid}") or [k for k in c["show"] if k in have]
        if c["type"] == "map":
            o = [None] + have; opt["over"] = st.selectbox("Second result as lines on the map", o, index=o.index(opt.get("over")) if opt.get("over") in o else 0, format_func=lambda k: "none" if k is None else out_name(k), key=f"pd_over_{cid}")
        if c["type"] == "curves" and not c.get("groups"):
            q = st.columns([1, 2, 2], vertical_alignment="bottom")
            two = q[0].checkbox("Two results in one picture", bool(opt.get("pair")), key=f"pd_two_{cid}")
            p0 = opt.get("pair") or [have[0], "LCOE" if "LCOE" in have else have[-1]]
            l = q[1].selectbox("left axis", have, index=have.index(p0[0]), format_func=out_name, key=f"pd_pl_{cid}", disabled=not two); r_ = q[2].selectbox("right axis", have, index=have.index(p0[1]), format_func=out_name, key=f"pd_pr_{cid}", disabled=not two)
            opt["pair"] = [l, r_] if two else None
            opt["rel"] = st.checkbox("One picture with all chosen results, as change in % against the present design", opt.get("rel", False), key=f"pd_rel_{cid}")
    o = case_options(c); pics = Z.pictures(c, **o); ext, mime = Z.FORMATS[sty["fmt"]]
    q = st.columns(4); base = Z.slug(c["name"]); frozen = json.loads(json.dumps(c, default=float)); s1 = dict(sty)
    q[0].download_button("This case (ZIP)", lambda: Z.case_zip(frozen, o, s1), f"{base}.zip", "application/zip", icon="⬇️", type="primary", width="stretch", key=f"pd_dz_{cid}", on_click="ignore", help="All pictures, one figure with all pictures together, the Excel table and the captions")
    q[1].download_button("Numbers (Excel)", lambda: Z.case_book(frozen), f"{base}.xlsx", icon="⬇️", width="stretch", key=f"pd_dx_{cid}", on_click="ignore")
    q[2].download_button("Numbers (CSV)", lambda: Z.case_csv(frozen), f"{base}.csv", "text/csv", icon="⬇️", width="stretch", key=f"pd_dc_{cid}", on_click="ignore")
    q[3].download_button(f"All in one figure ({sty['fmt']})", lambda: Z.render_all(frozen, Z.pictures(frozen, **o), s1), f"{base}_all.{ext}", mime, icon="⬇️", width="stretch", key=f"pd_da_{cid}", on_click="ignore", disabled=len(pics) < 2)
    if c["type"] in ("curves", "blocks", "map") and any(r.get("GWh") is None for r in c["rows"]):
        st.warning("Empty points are not possible: not enough places for the mirrors, or the CO₂ cycle does not fit to the salt.")
    wide = c["type"] == "sens" or sty["width"] > 100
    cols = st.columns(1 if wide else 2, gap="large")
    for i, p in enumerate(pics):
        with cols[i % len(cols)]:
            st.markdown(f"**{p[1]}**")
            st.image(picture(cid, c["name"], p[0], json.dumps(o), json.dumps(sty), c, p), width="stretch" if not wide else 900)
            st.caption(p[3])
            st.download_button(f"This picture ({sty['fmt']})", lambda i=i: Z.render(frozen, Z.pictures(frozen, **o)[i], s1), f"{base}_{Z.slug(p[1])}.{ext}", mime, key=f"pd_dp_{cid}_{p[0]}", on_click="ignore", icon="⬇️")
    with st.expander("The numbers"):
        for n, rows in Z.tables(c)[:3 if c["type"] != "unc" else 2]:
            st.markdown(f"**{n}**"); st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    if {"T4", "T_hot"} & {c.get("x"), c.get("y")} and kind:
        st.caption("The hot salt and the turbine inlet move together: the salt is always warmer. Above 600 °C this needs another salt than solar salt, and its data are not in this model.")
    st.markdown("**Stop and think.** Where is the best point? How steep is the curve next to it? Which physical reason makes the curve turn? Would the answer be the same in your country and in a colder one?")
    st.caption(NOTE)


if is_teacher():
    with st.expander("For the lecturer: sample example and check", expanded=not S.get("pd_sample_on")):
        st.markdown("Students do not see this box.")
        c = st.columns(2)
        with c[0]:
            st.markdown("**1. Sample example.** Fills all five steps for the class place near Shams 1, as if a student had finished the notebooks. It replaces the values that you typed.")
            st.button("Load the sample example", type="primary", on_click=load_sample)
        with c[1]:
            st.markdown("**2. Check.** Tests every part of the page, also the connection to NASA, and compares with known values. It takes about half a minute.")
            if st.button("Check everything now"):
                with st.spinner("Testing ..."):
                    S["pd_check"] = check_all()
        if S.get("pd_check"):
            bad = sum("OK" not in q["Result"] for q in S["pd_check"])
            (st.error if bad else st.success)(f"{bad} of {len(S['pd_check'])} tests need a look." if bad else f"All {len(S['pd_check'])} tests are OK.")
            st.dataframe(S["pd_check"], hide_index=True, width="stretch", height=35 * len(S["pd_check"]) + 40)
        if S.get("pd_sample_on"):
            st.markdown("""
**What to look at in the sample**

| Step | Look at | You should see |
|---|---|---|
| 1 Place and plant | the table “Your notebook and the app” at the bottom | a green box: the results agree |
| 2 CO₂ cycle | T-s diagram, states, box at the bottom | 41.0 % in the app and in the notebook |
| 3 Parametric study | it starts by itself: the standard set for an article. Open one case after the other | a list of cases, each with its graphs, tables and download buttons |
| 4 Optimization | it starts by itself: lowest cost. Then try the other goals | best design, map, number of designs that are almost as good |
| 5 Download | press “Prepare my files”, then download | one ZIP with Excel, figures and `plant_design.json` |
""")
        st.markdown("**Test files for the upload in step 1**, as a student has them in Google Drive:")
        c = st.columns(3)
        c[0].download_button("tower_design.json", files["tower_design.json"], "tower_design.json", "application/json", width="stretch")
        c[1].download_button("sco2_cycle.json", files["sco2_cycle.json"], "sco2_cycle.json", "application/json", width="stretch")
        h = [f"{x:%Y%m%d%H}" for x in pd.date_range("2023-01-01", periods=8760, freq="h")]
        c[2].download_button("nasa_23.57_53.71_2023.json", json.dumps({"properties": {"parameter": {n: dict(zip(h, np.nan_to_num(a, nan=-999).round(1).tolist())) for n, a in zip(("ALLSKY_SFC_SW_DNI", "T2M"), E.class_data)}}}), "nasa_23.57_53.71_2023.json", "application/json", width="stretch")

kind = BLOCKS[V["block"]]
step = st.segmented_control("Step", STEPS, default=STEPS[0], key="pd_step", label_visibility="collapsed") or STEPS[0]

# ================================================================ 1
if step == STEPS[0]:
    with st.expander("Start with the results of your notebooks (tower_design.json and sco2_cycle.json)"):
        st.markdown("The two files are in your Google Drive, in the folder `countries/<your code>`. The app takes your values and later compares its results with yours.")
        st.markdown("You can also open the file `my_plant_designer_work.json` that you saved in step 5. It brings back all values and cases.")
        up = st.file_uploader("Your files", type="json", accept_multiple_files=True, label_visibility="collapsed")

        def take():
            for f in up:
                try:
                    j = json.loads(f.getvalue())
                    if "plant_designer_work" in j:
                        open_work(j)
                    else:
                        use_file(j)
                except Exception:
                    continue
        st.button("Use these files", on_click=take, disabled=not up, type="primary")
    a, b = st.columns([1, 2], gap="large")
    with a:
        st.subheader("Place")
        c = st.columns(2)
        num("Latitude, °N", "lat", -60.0, 60.0, 0.01, where=c[0]); num("Longitude, °E", "lon", -180.0, 180.0, 0.01, where=c[1])
        st.selectbox("Hourly sunlight", SOURCES_H, key="pd_source")
        if S["pd_source"] == SOURCES_H[2]:
            f = st.file_uploader("nasa_....json", type="json")
            if f:
                try:
                    S["pd_upload_data"], S["pd_upload_name"] = read_nasa(json.loads(f.getvalue())), f.name
                except Exception:
                    st.error("This is not the hourly NASA file. Notebook 02 saves it with the name nasa_<lat>_<lon>_2023.json.")
        num("DNI of the solar map, kWh/m² per year", "dni_map", 0, 3500, 10, "The value that notebook 02 prints for your place. The hours are scaled to this sum. 0: do not scale.")
        st.subheader("Plant")
        st.selectbox("Power block", list(BLOCKS), key="pd_block", help="The values of the CO₂ cycle are in step 2.")
        num("Electric power, MW", "P", 5.0, 150.0, 5.0)
        if kind is None:
            num("Efficiency of the power block, %", "eta", 20.0, 55.0, 0.5)
        c = st.columns(2)
        num("Solar multiple", "SM", 1.0, 6.0, 0.1, "Heat of the receiver at noon on 21 March, divided by the heat that the power block needs", c[0]); num("Storage, hours", "hours", 0.0, 18.0, 1.0, None, c[1])
        num("Tower height, m", "H", 80, 300, 10, None, c[0]); num("One mirror, m²", "mirror", 20, 200, 10, None, c[1])
        num("Clean mirrors, %", "clean", 60, 100, 1, "Share of the light that dust leaves", c[0]); num("DNI at the design point, W/m²", "dni_design", 500, 1000, 10, None, c[1])
        num("Hot salt, °C", "T_hot", 450, 750, 5, "Solar salt breaks down above about 600 °C", c[0])
        if kind is None:
            num("Cold salt, °C", "T_cold", 260, 450, 5, None, c[1])
    with b:
        dni, T_air, raw, src = sunlight()
        r = run(V, kind, dni, T_air, full=True)
        bad = why_not(V, kind, r)
        if bad:
            st.error(bad)
        else:
            m = st.columns(4)
            m[0].metric("Electricity per year", f"{r['GWh']:.0f} GWh"); m[1].metric("Capacity factor", f"{r['CF']:.2f}"); m[2].metric("Heliostats", f"{r['n']:,}"); m[3].metric("Salt", f"{r['salt']:,.0f} t")
            m = st.columns(4)
            m[0].metric("Receiver", f"{r['area']:.0f} m²"); m[1].metric("Hot tank", f"{r['volume']:,.0f} m³"); m[2].metric("Land of the circle", f"{r['land']:.1f} km²"); m[3].metric("Heat not used", f"{r['lost']:.1f} %")
            F = get_field(V); n = int(r["n"])
            c1, c2 = st.columns(2)
            with c1:
                f = go.Figure([go.Scattergl(x=F.X[n:], y=F.Y[n:], mode="markers", marker=dict(size=2, color="#D5DFE2"), name="free place", hoverinfo="skip"),
                               go.Scattergl(x=F.X[:n], y=F.Y[:n], mode="markers", marker=dict(size=3, color=100 * F.eff_year[:n], colorscale="Viridis", colorbar=dict(title="%", thickness=12)), name="mirror", hovertemplate="%{x:.0f} m east, %{y:.0f} m north<br>%{marker.color:.1f} %"),
                               go.Scatter(x=[0], y=[0], mode="markers", marker=dict(symbol="triangle-up", size=12, color="#C0392B"), name="tower")])
                f.update_yaxes(scaleanchor="x", title="north, m"); f.update_xaxes(title="east, m")
                st.markdown("**Mirror field**, efficiency of the year"); chart(f, 420, showlegend=False)
            with c2:
                mon = [r["elec"][E.MONTH == i].sum() / 1e9 for i in range(12)]
                f = go.Figure(go.Bar(x=list(range(1, 13)), y=mon, marker_color=TEAL, hovertemplate="month %{x}: %{y:.1f} GWh<extra></extra>"))
                f.update_xaxes(title="month", dtick=1); f.update_yaxes(title="GWh", gridcolor="#E3EAEC")
                st.markdown("**Electricity of each month**"); chart(f, 420)
            day = st.slider("Four days from day", 1, 361, 172, help="Day 172 is 21 June, day 355 is 21 December")
            i = slice((day - 1) * 24, (day + 3) * 24); x = (np.arange(96) + V["lon"] / 15 + .5)
            f = go.Figure([go.Scatter(x=x, y=r["heat"][i] / 1e6, fill="tozeroy", line=dict(color="#E9A820"), name="heat from the receiver, MW"), go.Scatter(x=x, y=r["elec"][i] / 1e6, line=dict(color=TEAL, shape="hv", width=3), name="electricity, MW"),
                           go.Scatter(x=x, y=100 * r["level"][i], line=dict(color=ORANGE, dash="dash"), name="tank, %")])
            f.update_xaxes(title="solar time, h", dtick=12, gridcolor="#E3EAEC"); f.update_yaxes(gridcolor="#E3EAEC"); chart(f, 320)
            st.caption(f"Sunlight: {src}. NASA sum {raw:.0f} kWh/m² per year, used here {dni.sum() / 1000:.0f} kWh/m². {NOTE}")
            nb = S.get("pd_nb2")
            if nb:
                st.subheader("Your notebook and the app")
                q0 = r
                if kind is not None:
                    st.caption("Notebook 02 has a power block with a fixed efficiency. So this table uses the fixed efficiency too, not the CO₂ cycle.")
                    q0 = run(V, None, dni, T_air)
                T = [(t, nb.get(k), q) for t, k, q in (("Heliostats", "heliostats", q0["n"]), ("Receiver, m²", "receiver_m2", q0["area"]), ("Salt, t", "salt_t", q0["salt"]), ("Electricity, GWh", "GWh_year", q0["GWh"]), ("Capacity factor", "capacity_factor", q0["CF"])) if nb.get(k)]
                st.dataframe([{"": t, "Notebook 02": nice(p), "App": nice(q), "Difference": f"{100 * (q / p - 1):+.1f} %"} for t, p, q in T], hide_index=True, width="stretch")
                if all(abs(q / p - 1) < 0.02 for t, p, q in T):
                    st.success("The two results agree. You can trust your own code.")
                else:
                    st.warning("The results differ by more than 2 %. Did you change a value here, or another constant in the notebook? Find the reason before you go on.")

# ================================================================ 2
elif step == STEPS[1]:
    a, b = st.columns([1, 2], gap="large")
    with a:
        k2 = {"Simple recuperated cycle": "simple", "Recompression cycle": "recompression"}
        name = st.radio("Cycle", list(k2), index=int(kind == "recompression"), key=f"pd_cyc_{kind}")
        kc = k2[name]
        num("Compressor inlet T1, °C", "T1", 32.0, 60.0, 1.0, "In a hot country with air cooling: about 12 K above the air")
        c = st.columns(2)
        num("Low pressure, bar", "p_low", 75.0, 130.0, 1.0, None, c[0]); num("High pressure, bar", "p_high", 150.0, 320.0, 5.0, None, c[1])
        num("Turbine inlet, °C", "T4", 400.0, 735.0, 5.0, "At least 10 K below the hot salt", c[0]); num("Pinch of the recuperators, K", "pinch", 5.0, 70.0, 1.0, "Smallest temperature difference inside", c[1])
        num("Compressor efficiency, %", "eta_c", 60.0, 95.0, 1.0, None, c[0]); num("Turbine efficiency, %", "eta_t", 60.0, 97.0, 1.0, None, c[1])
        num("Pressure loss in each heat exchanger side, %", "dp", 0.0, 4.0, 0.1, "Notebook 03 uses 1 %", c[0])
        if kc == "recompression":
            num("Split to the second compressor, %", "split", 5.0, 50.0, 1.0)
        st.button("Use this cycle in the plant", type="primary", on_click=lambda: S.update(pd_block=[q for q, w in BLOCKS.items() if w == kc][0]), disabled=kind == kc)
        if kind == kc:
            st.caption("The plant uses this cycle.")
    with b:
        cy = one_cycle(STAMP, kc, **cycle_args(V))
        dni, T_air, raw, src = sunlight()
        r = run(V, kc, dni, T_air)
        m = st.columns(4)
        m[0].metric("Cycle efficiency", f"{100 * cy['eta']:.1f} %"); m[1].metric("Net work", f"{cy['w'] / 1000:.1f} kJ/kg"); m[2].metric("CO₂ flow", f"{r['flow']:.0f} kg/s"); m[3].metric("Recuperators", f"{r['recup']:.0f} MW", help=f"UA = {r['ua']:.1f} MW/K")
        bad = why_not(V, kc, r)
        if bad:
            st.error(bad)
        f = go.Figure(); s, t = E.dome(); f.add_trace(go.Scatter(x=s, y=t, line=dict(color="#B7C4C8", width=1), name="liquid and gas", hoverinfo="skip"))
        for (n_, s, t), cl in zip(E.ts_lines(cy), [GREY, TEAL, ORANGE, GREY, TEAL, "#4C9FB5"] if kc == "simple" else [GREY, TEAL, TEAL, ORANGE, GREY, TEAL, TEAL, "#4C9FB5", "#8E6BBF"]):
            f.add_trace(go.Scatter(x=s, y=t, line=dict(color=cl, width=3), name=n_, hovertemplate="s %{x:.3f} kJ/(kg K), %{y:.0f} °C"))
        tab = E.table(cy)
        f.add_trace(go.Scatter(x=[q["s, kJ/(kg K)"] for q in tab], y=[q["T, °C"] for q in tab], mode="markers+text", text=["" if q["state"] in ("3a", "3b") else q["state"] for q in tab], textposition="top center", textfont=dict(size=16), marker=dict(size=7, color=INK), name="states"))
        f.update_xaxes(title="entropy, kJ/(kg K)", gridcolor="#E3EAEC"); f.update_yaxes(title="temperature, °C", gridcolor="#E3EAEC"); chart(f, 460, showlegend=False)
        st.dataframe(pd.DataFrame(tab).round(3), hide_index=True, width="stretch")
        if not bad:
            st.markdown("**The same solar tower with this cycle**")
            m = st.columns(4)
            m[0].metric("Cold salt", f"{r['T_cold']:.0f} °C"); m[1].metric("Salt", f"{r['salt']:,.0f} t"); m[2].metric("Heliostats", f"{r['n']:,}"); m[3].metric("Electricity per year", f"{r['GWh']:.0f} GWh")
        nb = S.get("pd_nb3")
        if nb:
            row = next((q for q in nb["table"] if q["cycle"] == kc), None)
            if row:
                st.subheader("Your notebook and the app")
                st.markdown(f"Notebook 03 found **{100 * row['efficiency']:.1f} %** with its best low pressure" + (" and split" if kc == "recompression" else "") + f". The app has **{100 * cy['eta']:.1f} %** for the values on the left. Type the values of your best point to compare.")
                if abs(cy["eta"] - row["efficiency"]) < 0.004:
                    st.success("The two results agree.")
        st.caption(NOTE)

# ================================================================ 3
elif step == STEPS[2]:
    step3()

# ================================================================ 4
elif step == STEPS[3]:
    st.markdown("The computer finds the best number, but only for the question that you ask, and only as good as the model and the prices.")
    auto = S.pop("pd_auto4", None)
    S.update(auto or {})
    if not st.checkbox("I finished notebooks 02 and 03, and I compared their results with this app.", key="pd_agree"):
        st.info("First your own code, then the optimizer. Compare your results in steps 1 and 2, then tick the box.")
        st.stop()
    GO = {"Highest efficiency of the CO₂ cycle": "eta", "Fewest mirrors for the electricity": "GWh_per_1000", "Lowest cost: field, tank and tower": "LCOE", "Lowest cost: everything, also the cycle": "whole"}
    if kind is None:
        GO = {k: v for k, v in GO.items() if v in ("GWh_per_1000", "LCOE")}
        st.caption("Choose a CO₂ cycle in step 1 or 2 to optimize the cycle too.")
    goal = GO[st.radio("What is the best design?", list(GO), key=f"pd_goal_{kind}")]
    FREE = {"eta": "Free: low pressure" + (" and split" if kind == "recompression" else "") + ". All other values stay as in step 2.", "GWh_per_1000": "Free: solar multiple, storage and tower height. Without a smallest capacity factor the answer is a plant without a tank, so you must ask for one.",
            "LCOE": "Free: solar multiple, storage and tower height. The power block stays as it is.", "whole": "Free: low pressure" + (", split" if kind == "recompression" else "") + ", pinch of the recuperators, solar multiple, storage and tower height."}
    st.markdown(FREE[goal])
    if goal != "eta":
        c = st.columns(3)
        num("Smallest capacity factor, %", "cf_min", 0, 90, 5, None, c[0]); num("Largest land, km² (0: no limit)", "land_max", 0.0, 50.0, 0.5, None, c[1])
        Hs = c[2].slider("Tower heights to test, m", 100, 300, (140, 260), 20)
    if goal in ("LCOE", "whole"):
        with st.expander("Prices and their sources. Check them and use better ones for your country", expanded=False):
            st.markdown("The start values come from public reports, mostly for the USA and in dollars of 2017 to 2021. **They are not prices of your country.** Write your own source below.")
            c = st.columns(3)
            P_ = (("mirror", "Mirrors, USD/m²", 0.0, 500.0, 1.0), ("site", "Land work, USD/m² of mirrors", 0.0, 100.0, 1.0), ("salt_t", "Salt and tanks, USD per t of salt", 0.0, 10000.0, 50.0), ("steam_block", "Fixed power block, USD/kW", 0.0, 5000.0, 10.0),
                  ("bop", "Other equipment, USD/kW", 0.0, 2000.0, 10.0), ("heater_UA", "Salt to CO₂ heater, USD per W/K", 0.0, 20.0, 0.1), ("contingency", "Unforeseen, %", 0.0, 50.0, 1.0), ("epc", "Engineering and owner, %", 0.0, 50.0, 1.0),
                  ("om_fixed", "Operation, USD/kW per year", 0.0, 300.0, 1.0), ("om_var", "Operation, USD/MWh", 0.0, 50.0, 0.5), ("interest", "Interest, % per year", 0.0, 20.0, 0.5), ("years", "Life of the plant, years", 5.0, 40.0, 1.0))
            for i, (k, t, l, h, s_) in enumerate(P_):
                num(t, "pr_" + k, l, h, s_, where=c[i % 3])
            st.text_input("Your source for changed prices", key="pd_price_source")
            st.markdown("""
| Part | Start value | Source |
|---|---|---|
| Mirrors | 127 USD/m² | [NREL/TP-7A40-80482 (2022)](https://www.nrel.gov/docs/fy22osti/80482.pdf) |
| Land work, other equipment, fixed (steam) power block, unforeseen, engineering, operation | 16 USD/m², 290 and 1 040 USD/kW, 7 %, 13 %, 66 USD/kW and 3.5 USD/MWh | [NREL/TP-5500-72856 (2019), Table 3](https://www.nrel.gov/docs/fy19osti/72856.pdf) |
| Salt and tanks | 22 USD/kWh of heat, the same report. Here changed to 2 547 USD/t, because 1 kWh needs 8.6 kg of salt between 290 °C and 565 °C | own calculation |
| Tower | 3 000 000 · exp(0.0113 · height) | start values of the program SAM ([NREL-PySAM 8.0.0](https://pypi.org/project/NREL-PySAM/)) |
| Receiver | 103 000 000 · (area / 1571)^0.7 | the same |
| CO₂ turbine, compressors, generator, recuperators, air cooler | power laws, with their installation factors | [Weiland, Lance, Pidaparti (2019)](https://www.osti.gov/servlets/purl/1601743), [slides](https://www.osti.gov/servlets/purl/1640798). Uncertainty between −40 % and +48 % |
| Salt to CO₂ heater | 3.5 USD per W/K | [Carlson and others (2017)](https://www.osti.gov/servlets/purl/1427953). The authors say that no reliable price exists. **This is the weakest number** |
| Interest and life | 7 %, 25 years | teaching values, no source |

No change of prices since these years, no tax, no price for the land.
""")
    sig = json.dumps([goal, kind, {k: V[k] for k in DEFAULT if k not in ("agree", "why", "country", "price_source")}, Hs if goal != "eta" else 0], default=str)
    if st.button("Find the best design", type="primary") or auto:
        dni, T_air, raw, src = sunlight()
        bar = st.progress(0.0, "Searching ...")
        tell = lambda p: bar.progress(min(1.0, float(p)), "Searching ...")
        now = run(V, kind, dni, T_air)
        a = cycle_args(V)
        if goal == "eta":
            a.pop("p_low"); a.pop("split")
            best, grid = E.best_cycle(kind, tell=tell, **a)
            res = dict(best={"p_low": best["p_low"], **({"split": 100 * best["split"]} if kind == "recompression" else {})}, grid=grid, eta=best["eta"], ok=best["ok"])
        else:
            Fs = [get_field(V, h) for h in range(Hs[0], Hs[1] + 1, 20)]
            arg = dict(cf_min=V["cf_min"] / 100, land_max=V["land_max"] or None, prices=prices(V), dni_design=float(V["dni_design"]))
            if goal == "whole":
                for q in ("p_low", "split", "pinch"):
                    a.pop(q)
                w = E.best_whole(kind, Fs, dni, T_air, V["P"] * 1e6, tell=tell, **arg, **a)
                D, b = (w["designs"], w["best"]) if w else (None, None)
            else:
                D, b, good, shape = E.best_plant(goal, Fs, dni, T_air, V["P"] * 1e6, cyc=one_cycle(STAMP, kind, **a) if kind else None, eta=V["eta"] / 100, T_hot=float(V["T_hot"]), T_cold=float(V["T_cold"]), **arg)
                w = dict(good=good, shape=shape)
            if b is None:
                res = dict(ok=False)
            else:
                res = dict(ok=True, best={"SM": float(D["SM"][b]), "hours": float(D["hours"][b]), "H": int(D["H"][b])}, shape=w["shape"], good=w["good"], goal=goal, sm=E.SMS, hrs=E.HRS, Hs=[f.H for f in Fs], v=np.where(w["good"], D[goal if goal != "whole" else "LCOE"], np.nan))
                if goal == "whole":
                    cy = w["cycle"]
                    res["best"].update(p_low=cy["p_low"], pinch=cy["pinch"], **({"split": 100 * cy["split"]} if kind == "recompression" else {}))
                    res["cloud"] = [(100 * q["eta"], float(l), q["pinch"], q["p_low"]) for q, l, o in zip(w["cycles"], w["cycle_LCOE"], w["cycle_ok"]) if o]
        if res["ok"]:
            res["new"] = run({**V, **res["best"]}, kind, dni, T_air); res["now"] = now; res["now_v"] = {k: V[k] for k in res["best"]}; res["now_ok"] = bool(now["ok"])
        bar.empty()
        S["pd_opt"] = dict(res, sig=sig, name=[k for k, q in GO.items() if q == goal][0], g=goal, kind=kind, block=V["block"], cf_min=V["cf_min"], land_max=V["land_max"])
    o = S.get("pd_opt")
    if o and o["g"] == goal and o["kind"] == kind:
        if not o["ok"]:
            st.error("No design fulfils your conditions. Lower the capacity factor, allow more land or higher towers.")
            st.stop()
        if all(abs(V[k] - v) < 0.06 for k, v in o["best"].items()):
            st.success("The plant uses this design now. Look at it in step 1 and download it in step 5.")
        elif o["sig"] != sig:
            st.warning("You changed a value after this search. Press the button again.")
        LAB = {"SM": ("Solar multiple", "{:.2f}"), "hours": ("Storage, h", "{:.0f}"), "H": ("Tower height, m", "{:.0f}"), "p_low": ("Low pressure, bar", "{:.1f}"), "split": ("Split, %", "{:.1f}"), "pinch": ("Pinch, K", "{:.1f}")}
        st.subheader("Best design and your present design")
        T = [{"": LAB[k][0], "Now": LAB[k][1].format(o["now_v"][k]), "Best": LAB[k][1].format(v)} for k, v in o["best"].items()]
        T += [{"": OUT[k][0], "Now": OUT[k][2].format(OUT[k][1] * o["now"][k]) if o["now_ok"] else "not possible", "Best": OUT[k][2].format(OUT[k][1] * o["new"][k])} for k in ("eta", "n", "salt", "GWh", "CF", "recup", "capex", "LCOE") if k in o["new"]]
        o["table"] = T
        st.dataframe(T, hide_index=True, width="stretch", height=35 * len(T) + 40)

        def use():
            for k, v in o["best"].items():
                S["pd_" + k] = type(DEFAULT[k])(round(v, 1) if k != "SM" else v)
        st.button("Use the best design in the plant", on_click=use)
        if goal == "eta":
            g = o["grid"]; e = 100 * np.array(g["eta"]); e[e < 0] = np.nan
            if kind == "simple":
                f = go.Figure(go.Scatter(x=g["p"], y=e[0], mode="lines+markers", line=dict(color=TEAL, width=3), name="efficiency")); f.update_yaxes(title="efficiency, %", gridcolor="#E3EAEC")
            else:
                f = go.Figure(go.Contour(x=g["p"], y=100 * np.array(g["x"]), z=e, colorscale="Viridis", contours=dict(showlabels=True), colorbar=dict(title="%"))); f.update_yaxes(title="split, %")
            f.add_trace(go.Scatter(x=[o["best"]["p_low"]], y=[100 * o["eta"] if kind == "simple" else o["best"]["split"]], mode="markers", marker=dict(symbol="star", size=18, color=ORANGE, line=dict(color="white", width=1)), name="best"))
            f.update_xaxes(title="low pressure, bar"); chart(f, 440, showlegend=False)
            ok = np.nanmax(e, 0) > 100 * o["eta"] - 0.5; p = np.array(g["p"])[ok]
            if len(p):
                box(f"With a low pressure between {p.min():.0f} and {p.max():.0f} bar the efficiency stays within 0.5 percentage points of the best value" + (", if the split is adapted" if kind == "recompression" else "") + ". The best point is " + ("flat, so an exact value is not important." if np.ptp(p) >= 15 else "narrow, so the choice of the pressure matters."))
        else:
            A = o["v"].reshape(o["shape"]); iH = o["Hs"].index(o["best"]["H"]); less = goal != "GWh_per_1000"
            bv = np.nanmin(A) if less else np.nanmax(A)
            lab = "USD/MWh" if less else "GWh per 1000 mirrors"
            c1, c2 = st.columns([3, 2])
            with c1:
                f = go.Figure(go.Contour(x=o["hrs"], y=o["sm"], z=A[iH], colorscale="Viridis_r" if less else "Viridis", contours=dict(showlabels=True, **({"start": float(bv), "end": float(bv * 1.6), "size": float(bv * 0.05)} if less else {})), colorbar=dict(title=lab)))
                f.add_trace(go.Scatter(x=[o["best"]["hours"]], y=[o["best"]["SM"]], mode="markers", marker=dict(symbol="star", size=18, color=ORANGE, line=dict(color="white", width=1)), name="best"))
                f.update_xaxes(title="storage, h"); f.update_yaxes(title="solar multiple"); st.markdown(f"**All fields and tanks, tower {o['best']['H']} m** ({lab})"); chart(f, 440, showlegend=False)
            with c2:
                h = [(np.nanmin(q) if less else np.nanmax(q)) if np.isfinite(q).any() else np.nan for q in A]
                f = go.Figure(go.Bar(x=[f"{q:.0f} m" for q in o["Hs"]], y=h, marker_color=[ORANGE if i == iH else TEAL for i in range(len(h))], text=[f"{q:.0f}" if q == q else "" for q in h]))
                f.update_yaxes(title=lab, gridcolor="#E3EAEC"); st.markdown("**Best result for each tower height**"); chart(f, 440)
            near = np.argwhere(A <= 1.02 * bv if less else A >= bv / 1.02)
            box(f"White areas are not possible or do not fulfil your conditions. {len(near)} designs are not more than 2 % worse than the best one. They have a solar multiple from {o['sm'][near[:, 1]].min():g} to {o['sm'][near[:, 1]].max():g}, a tank from {o['hrs'][near[:, 2]].min():g} to {o['hrs'][near[:, 2]].max():g} hours and a tower from {np.array(o['Hs'])[near[:, 0]].min():.0f} to {np.array(o['Hs'])[near[:, 0]].max():.0f} m. You can choose between them for other reasons, for example land or the evening demand.")
            edge = [t for t, b_ in (("solar multiple", o["best"]["SM"] >= 6), ("storage", o["best"]["hours"] >= 18), ("tower height", o["best"]["H"] in (o["Hs"][0], o["Hs"][-1]) and len(o["Hs"]) > 1), ("pinch", o["best"].get("pinch", 9) <= 5.5)) if b_]
            if edge:
                st.warning(f"The best value is at the limit of the search: {', '.join(edge)}. The real best point can be outside. Say this in your article.")
            if goal == "whole":
                q = np.array(o["cloud"])
                f = go.Figure(go.Scatter(x=q[:, 0], y=q[:, 1], mode="markers", marker=dict(size=8, color=q[:, 2], colorscale="Viridis", colorbar=dict(title="pinch, K")), customdata=q[:, 3], hovertemplate="efficiency %{x:.1f} %<br>%{y:.1f} USD/MWh<br>low pressure %{customdata:.0f} bar<extra></extra>"))
                f.update_xaxes(title="cycle efficiency, %", gridcolor="#E3EAEC"); f.update_yaxes(title="USD/MWh", gridcolor="#E3EAEC"); st.markdown("**Each point is one CO₂ cycle, all with the field and tank of the best design.** The cycle with the highest efficiency is not always the cheapest one."); chart(f, 420)
            if less:
                q = dict(o["new"]["parts"]); st.markdown("**Investment of the best design, million USD, without unforeseen cost and engineering**")
                f = go.Figure(go.Bar(x=[v / 1e6 for v in q.values()], y=list(q), orientation="h", marker_color=TEAL, text=[f"{v / 1e6:.0f}" for v in q.values()])); f.update_yaxes(autorange="reversed"); f.update_xaxes(title="million USD", gridcolor="#E3EAEC"); chart(f, 340)
        st.markdown("**Stop and think.** Change one price or one condition and search again. Does the best design stay the same? If a small change moves it far, the result is weak, and you must say so.")
        st.caption(NOTE + " A real project uses ray tracing, part load, real offers and a bank.")

# ================================================================ 5
else:
    st.markdown("Everything for your article and for your folder on GitHub.")
    c = st.columns(2)
    c[0].text_input("Your country", key="pd_country"); c[1].text_input("Name of the design", "design_1", key="pd_name")
    st.text_area("Why this design? (three or four sentences, with numbers)", key="pd_why")
    dni, T_air, raw, src = sunlight()
    r = run(V, kind, dni, T_air, full=True)
    bad = why_not(V, kind, r)
    if bad:
        st.error(bad); st.stop()
    st.dataframe([{"Group": Z.OUT[k][1], "Result": Z.name(k), "Value": f"{r['flat'][k]:,.{Z.OUT[k][2]}f}"} for k in Z.OUT if k in r["flat"]], hide_index=True, width="stretch")

    nc = len(S.get("pd_cases", []))
    st.markdown(f"You have **{nc} cases** from step 3." + ("" if nc else " Run some studies in step 3 first: an article needs them."))
    sty = {**S.get("pd_style", Z.STYLE), "fmt": "PNG" if S.get("pd_style", Z.STYLE)["fmt"] == "TIFF" else S.get("pd_style", Z.STYLE)["fmt"]}
    c = st.columns(3)
    with c[0]:
        st.markdown("**All files (ZIP)**  \nExcel table, all figures, one folder for each case, hourly values and `plant_design.json`")
        if st.button("Prepare my files", type="primary"):
            with st.spinner("Drawing the figures and writing the tables ..."):
                S["pd_zip"] = pack(V, kind, r, dni, T_air, src)
        if "pd_zip" in S:
            st.download_button("Download the ZIP file", S["pd_zip"], file_name="plant_design.zip", mime="application/zip", icon="⬇️")
    with c[1]:
        st.markdown("**Article kit (Word)**  \nTables of inputs, results and prices, and all figures with numbers and captions. The text is your work")
        if st.button("Prepare the article kit", disabled=not nc):
            with st.spinner("Writing the Word file ..."):
                C = S["pd_cases"]
                S["pd_kit"] = Z.article_kit(C, [case_options(q) for q in C], sty, S.get("pd_name"), V["country"], r["flat"], {k: V[k] for k in Z.used_inputs(V, kind)}, prices(V), src, V["price_source"])
        if "pd_kit" in S:
            st.download_button("Download the Word file", S["pd_kit"], file_name="article_kit.docx", icon="⬇️")
    with c[2]:
        st.markdown("**My work (JSON)**  \nThe app forgets everything when you close it. Save this file and open it again in step 1")
        st.download_button("Save my work", save_work(), file_name="my_plant_designer_work.json", mime="application/json", icon="💾")
    st.caption("The files have the values from the moment when you pressed “Prepare”. Press it again after a change.")
    st.markdown("Put `plant_design.json` and the figures that you use in your country folder on GitHub. In the article, write which values you chose, where the prices come from, and that the model is a first design.")
