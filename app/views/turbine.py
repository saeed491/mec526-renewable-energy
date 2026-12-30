import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import io, types, zipfile
from common import *
from release import *
import numpy as np
import plotly.graph_objects as go

setup()
st.markdown("<style>div[data-testid='stMetricValue'] {font-size: 1.45rem;}</style>", unsafe_allow_html=True)
st.title("Wind turbine designer")
st.markdown("Which turbine fits the wind of your place? Compare the types, design your own turbine, find the best size and download your results.")
if not is_open(6):
    st.info("🔒 The wind turbine designer opens with session 6. Your lecturer opens it during the course.")
    with st.expander("Lecturer: open it with your password"):
        with st.form("wt_login", border=False):
            w = st.text_input("Password", type="password")
            if st.form_submit_button("Open", type="primary"):
                time.sleep(1)
                if login(w):
                    st.rerun()
                st.error("Wrong password, or no password is set.")
    st.stop()


# ---------------------------------------------------------------- calculation code (locked together with session 6)
@st.cache_resource(show_spinner="Loading the calculation ...")
def load_engine(stamp, _files):
    e = types.ModuleType("wind_engine")
    exec(compile(_files["wind_engine.py"].decode(), "wind_engine.py", "exec"), e.__dict__)
    e.LIB = json.loads(_files["wind_library.json"])
    return e


files = bundle({"id": "s06_engine", "session": 6})
if files is None:
    st.error("The calculation cannot be opened. Please tell your lecturer.")
    st.stop()
STAMP = (CONTENT / "s06_engine.bin").stat().st_mtime
E = load_engine(STAMP, files)

NOTE = "First design with simple models. Not validated. Prices are levels of the USA in 2023 (NREL)."
SETTING = {"Open land": ("land", 0.14, 0.12), "Desert, very flat": ("land", 0.12, 0.10), "Trees, hills or houses": ("land", 0.22, 0.16), "Sea": ("sea", 0.10, 0.07)}
EXAMPLES = {  # name: lat, lon, speed, k, rho, setting, depth
    "Best site of the UAE map (tutorial)": (23.99, 51.752, 6.5, 2.57, 1.15, "Open land", 0), "Al Sila area, UAE (slides, notebook 05)": (24.02, 51.76, 6.3, 2.5, 1.15, "Open land", 0), "Delma Island, UAE": (24.49, 52.31, 5.8, 2.2, 1.15, "Open land", 0),
    "Sir Bani Yas Island, UAE": (24.32, 52.60, 6.0, 2.3, 1.15, "Open land", 0), "Sweihan, UAE (inland)": (24.535, 55.289, 5.6, 2.2, 1.12, "Desert, very flat", 0),
    "Strong wind on land (teaching values)": (0.0, 0.0, 9.0, 2.0, 1.20, "Open land", 0), "Shallow sea (teaching values)": (0.0, 0.0, 9.0, 2.1, 1.22, "Sea", 30), "Deep sea (teaching values)": (0.0, 0.0, 9.5, 2.1, 1.22, "Sea", 120)}
USES = {"A wind farm for the grid": "grid", "A village, an island or a factory": "village", "One house or farm": "house"}
KINDS_R = {"three": "Horizontal axis, 3 blades", "two": "Horizontal axis, 2 blades", "darrieus": "Vertical axis, Darrieus", "savonius": "Vertical axis, Savonius"}
STEPS = ["1 Place and wind", "2 Which type?", "3 Your turbine", "4 Best design", "5 Studies", "6 Download"]
DEFAULT = dict(lat=23.99, lon=51.752, speed=6.5, k=2.57, rho=1.15, setting="Open land", depth=30.0, v50=0.0, homes=1500, tip=0, use="A wind farm for the grid", why="",
               P=4500, sp=260, hub=110, kind="three", tipv=82, rate=7.0, years=25, losses=18.8, price=1.0, opex=43.0, choice="", agree=False, src="")
S = st.session_state
keep = S.setdefault("wt_keep", {})
for q_, v_ in DEFAULT.items():
    S["wt_" + q_] = S.get("wt_" + q_, keep.get(q_, v_))
    keep[q_] = S["wt_" + q_]
V = {q_: S["wt_" + q_] for q_ in DEFAULT}


def num(label, key, lo, hi, step, help=None, where=st, fmt=None):
    return where.number_input(label, lo, hi, step=step, key="wt_" + key, help=help, format=fmt or (None if isinstance(step, int) else "%.2f" if step < 0.1 else "%.1f"))


def put(**k):
    for a, b in k.items():
        S["wt_" + a] = keep[a] = b


def place_of(v):
    kind, shear, ti = SETTING[v["setting"]]
    wh = "land" if kind == "land" else ("floating" if v["depth"] > 60 else "fixed")
    return dict(speed=v["speed"], k=v["k"], rho=v["rho"], shear=shear, ti=ti, where=wh, depth=v["depth"], v50=v["v50"] or None)


PLACE = place_of(V)
SEA = PLACE["where"] != "land"
MONEY = dict(rate=V["rate"] / 100, years=int(V["years"]), cost_factor=V["price"])
SHOW = lambda x, d=0: f"{x:,.{d}f}".replace(",", " ")


def money(P):
    """losses and yearly cost: the values of step 3 for a wind farm on land, the reference values of NREL for the others"""
    return dict(MONEY, losses=V["losses"] / 100, opex=V["opex"]) if P >= 1500 and not SEA else MONEY


@st.cache_data(show_spinner=False, max_entries=4000)
def one(stamp, place, P, D, H, kind, tipv, extra):
    return E.turbine(dict(place), float(P), float(D), float(H), kind, tip_max=float(tipv), **dict(extra))


def mine(**new):
    v = {**V, **new}
    D = math.sqrt(4 * v["P"] * 1000 / (math.pi * v["sp"]))
    return one(STAMP, tuple(PLACE.items()), v["P"], D, v["hub"], v["kind"], v["tipv"], tuple(money(v["P"]).items()))


@st.cache_data(show_spinner="Trying all rotors and towers ...", max_entries=60)
def scan(stamp, place, P, sps, hubs, kind, tipv, tip, gap, extra):
    a = np.full((len(hubs), len(sps)), np.nan)
    for i, h in enumerate(hubs):
        for j, s in enumerate(sps):
            D = math.sqrt(4 * P * 1000 / (math.pi * s))
            if h - D / 2 >= gap and (not tip or h + D / 2 <= tip):
                a[i, j] = E.turbine(dict(place), float(P), D, float(h), kind, tip_max=float(tipv), **dict(extra))["lcoe"]
    return a


def png(draw, w=8, h=4.5):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False}):
        f, a = plt.subplots(figsize=(w, h))
        draw(a, f)
        f.tight_layout()
        b = io.BytesIO(); f.savefig(b, dpi=300); plt.close(f)
    return b.getvalue()


def slug(t):
    return "".join(q if q.isalnum() else "_" for q in t.lower()).strip("_").replace("__", "_")[:60]


def case_table(c):
    return case_table_(c).round(4)


def case_table_(c):
    n = c["names"]
    if c["kind"] in ("curve", "map", "types"):
        x = {"x": c["xn"], "y": "Turbine" if c["kind"] == "types" else c["yn"] or "y"}
        T = pd.DataFrame(c["rows"]).rename(columns={**{k: v for k, v in n.items()}, **x})
        T = T.loc[:, ~T.columns.duplicated()]
        return T.drop(columns="y") if "y" in T else T
    if c["kind"] == "sens":
        return pd.DataFrame(c["rows"]).rename(columns={"lcoe_lo": "USD/MWh with the smaller value", "lcoe_hi": "USD/MWh with the larger value", "net_lo": "MWh a year with the smaller value", "net_hi": "MWh a year with the larger value"})
    return pd.DataFrame(c["rows"])


@st.cache_data(show_spinner="Drawing ...", max_entries=60)
def case_files(js):
    """pictures (PNG, 300 dpi) and the table (CSV) of one study"""
    c = json.loads(js); out = {}; s = slug(c["name"]); rows = c["rows"]; COL = [TEAL, ORANGE, "#8A7B5A", "#A8442F", "#5B7DB1"]; f8 = lambda q: np.array([np.nan if v is None else v for v in q], float)
    if c["kind"] in ("curve", "types"):
        groups = list(dict.fromkeys(r["y"] for r in rows))
        for z in c["show"]:
            def d(a, f, z=z):
                for g, col in zip(groups, COL):
                    q = [r for r in rows if r["y"] == g]
                    a.plot([r["x"] for r in q], f8([r[z] for r in q]), "o-" if len(q) < 14 else "-", color=col, lw=2.2, label=None if g is None else (g if isinstance(g, str) else f"{c['yn']}: {g:g}"))
                a.axvline(c["now"], color=GREY, ls=":", lw=1.4); a.set(xlabel=c["xn"], ylabel=c["names"][z]); a.grid(alpha=.25)
                if groups != [None]: a.legend(frameon=False, fontsize=9)
            out[f"{s}_{z}.png"] = png(d, 6.6, 4.3)
    elif c["kind"] == "map":
        z = c["show"][0]; xs = sorted({r["x"] for r in rows}); ys = sorted({r["y"] for r in rows}); A = f8([r[z] for r in rows]).reshape(len(ys), len(xs))

        def d(a, f):
            q = a.contourf(xs, ys, A, 16, cmap="viridis_r" if z in ("lcoe", "capex_kW", "thrust") else "viridis"); f.colorbar(q, label=c["names"][z]); w = a.contour(xs, ys, A, 6, colors="white", linewidths=.7); a.clabel(w, fontsize=8, fmt="%g")
            a.plot(c["now"], c["nowy"], "o", ms=10, mfc="white", mec=INK, mew=2, label="your turbine"); a.set(xlabel=c["xn"], ylabel=c["yn"]); a.legend(frameon=True, fontsize=9)
        out[f"{s}.png"] = png(d, 7.4, 4.8)
    elif c["kind"] == "sens":
        def d(a, f):
            q = rows[::-1]; b0 = c["lcoe_b"]
            for i, r in enumerate(q):
                for k, col in (("lcoe_lo", TEAL), ("lcoe_hi", ORANGE)):
                    if r[k] is not None:
                        a.barh(i, r[k] - b0, left=b0, color=col, height=.62)
            lo = min([r[k] for r in q for k in ("lcoe_lo", "lcoe_hi") if r[k] is not None] + [b0]); hi = max([r[k] for r in q for k in ("lcoe_lo", "lcoe_hi") if r[k] is not None] + [b0]); a.set_xlim(lo - .06 * (hi - lo), hi + .06 * (hi - lo))
            a.axvline(b0, color=INK, lw=1); a.set_yticks(range(len(q)), [f"{r['Value']}\n{r['Smaller']:g} to {r['Larger']:g}" for r in q], fontsize=9); a.set_xlabel("Cost of electricity, USD/MWh")
            from matplotlib.patches import Patch
            a.legend(handles=[Patch(color=TEAL, label="smaller value"), Patch(color=ORANGE, label="larger value")], frameon=False, fontsize=9, loc="lower right")
        out[f"{s}.png"] = png(d, 7.6, .52 * len(rows) + 1.4)
    else:
        for h, r, xl, t in (("hist_net", rows[0], "Energy, MWh a year", "energy"), ("hist_lcoe", rows[1], "Cost of electricity, USD/MWh", "cost")):
            def d(a, f, h=h, r=r, xl=xl):
                n, e = map(np.array, c[h]); a.bar((e[1:] + e[:-1]) / 2, n / n.sum() * 100, width=np.diff(e), color=TEAL, alpha=.55)
                for k, col in (("P90 (careful)", "#A8442F"), ("P50 (middle)", INK), ("P10 (lucky)", ORANGE)):
                    a.axvline(r[k], color=col, lw=2, label=f"{k}: {r[k]:,.0f}".replace(",", " "))
                a.set(xlabel=xl, ylabel="Share of the cases, %"); a.legend(frameon=False, fontsize=9)
            out[f"{s}_{t}.png"] = png(d, 6.6, 4.3)
    out[f"{s}.csv"] = case_table(c).to_csv(index=False).encode("utf-8-sig")
    return out


step = st.segmented_control("Step", STEPS, default=STEPS[0], key="wt_step", label_visibility="collapsed") or STEPS[0]
GUIDE = {  # short version of Wind_Turbine_Designer_Tutorial.docx: what to do, what you must see (best site of the UAE map), a question
    0: ("Open the page “UAE energy sites”, choose Wind and the “Best site of notebook 04”, and click “Design a wind turbine here”. Or take the first example of the list. For your own country, upload `sites.geojson` from the folder `wind`.", "6.5 m/s, k 2.57, 1.15 kg/m³. Power in the wind 244 W/m², class III.", "Most hours are near 6 m/s, but most of the energy comes between 7 and 12 m/s. Why?"),
    1: ("Keep “A wind farm for the grid”, homes at 1 500 m, no limit for the tip. Then try a village and one house, and read the reasons in the table.", "“Large rotor for low wind” is first with 65 USD/MWh. The medium turbine needs 68, the small rotor 78.", "The small rotor is the cheapest turbine to buy. Why is its electricity the most expensive here?"),
    2: ("Start with 4 500 kW, 260 W/m², hub 110 m, tip speed 82 m/s. Open the four tabs one after the other.", "Rotor 148 m, 12 229 MWh a year, capacity factor 0.31, 68 USD/MWh, largest push 586 kN at 9.8 m/s.", "After 9.8 m/s the push falls although the wind gets stronger. What do the blades do?"),
    3: ("Look at the map first, then click “Take the best design as my turbine” and go back to step 3.", "The star is at 180 W/m² and 120 m, 65.1 USD/MWh. Your first idea is 4.2 % more expensive. 32 of 155 designs are within 2 % of the best one.", "The valley is flat. Which second reason would you use to choose: transport, height, noise?"),
    4: ("Take the best design of step 4 first. Choose “What matters most?” and run it. Then run “How sure is it?” two times: only with the wind atlas, and with an own measurement.", "Price level 49 to 81 USD/MWh, interest 56 to 75, wind speed 58 to 75. With the atlas only, the cost is between 52 and 117 USD/MWh. With a measurement it is between 59 and 83.", "The search in step 4 saved about 4 %. How much does a better knowledge of the wind bring?"),
    5: ("Write two sentences about your choice, tick the box and download. Open step 4 before, otherwise two sheets are missing.", "A ZIP file with an Excel table, two pictures, the design as JSON, your studies and the sources.", "Which value did you not check? Write it down now: it belongs into your article.")}
if st.toggle("Show the tutorial", key="wt_guide", help="A short guide for each step, with the numbers of the best site of the UAE map. Two full tutorials with pictures and tasks are on the page of session 6: the design, and the studies for the article."):
    g_ = GUIDE[STEPS.index(step)]
    st.info(f"**Do.** {g_[0]}\n\n**You must see** (best site of the UAE map). {g_[1]}\n\n**Think.** {g_[2]}")
st.markdown("---")

# ================================================================ step 1
if step == STEPS[0]:
    a, b = st.columns([1.1, 1.3], gap="large")
    with a:
        st.subheader("Your place")
        if str(V["why"]).startswith("Chosen on the page UAE energy sites"):
            st.success(f"📍 Place from the UAE map: {V['lat']:.3f} N, {V['lon']:.3f} E")

        def example():
            if not S["wt_example"]: return
            la, lo, sp, k, rho, se, de = EXAMPLES[S["wt_example"]]
            put(lat=la, lon=lo, speed=sp, k=k, rho=rho, setting=se, depth=float(de or 30))
        same = [i for i, (la_, lo_, sp_, *_) in enumerate(EXAMPLES.values()) if (la_, lo_, sp_) == (V["lat"], V["lon"], V["speed"])]
        st.selectbox("Start with an example", list(EXAMPLES), index=same[0] if same else None, placeholder="your own values", key="wt_example", on_change=example, help="The UAE values are read from the Global Wind Atlas 4 (100 m) and rounded.")
        up = st.file_uploader("Or your own place: `sites.geojson` from the folder `wind` (notebook 04)", type=["geojson", "json"])
        if up:
            try:
                F = json.load(up)["features"]
                names = {f"site {f['properties']['rank']}: {f['properties']['speed_m_s']} m/s, k {f['properties']['weibull_k']}": f for f in F}
                pick = st.radio("Your sites", list(names))

                def take():
                    f = names[pick]
                    put(lon=float(f["geometry"]["coordinates"][0]), lat=float(f["geometry"]["coordinates"][1]), speed=float(f["properties"]["speed_m_s"]), k=float(f["properties"]["weibull_k"]))
                st.button("Use this site", on_click=take, type="primary")
            except Exception:
                st.error("This file is not a list of wind sites. Take `sites.geojson` from the folder `wind` of your country.")
        c, d = st.columns(2)
        num("Latitude, north", "lat", -60.0, 75.0, 0.01, where=c)
        num("Longitude, east", "lon", -180.0, 180.0, 0.01, where=d)
        num("Mean wind speed at 100 m, m/s", "speed", 3.0, 13.0, 0.1, where=c, help="Global Wind Atlas, layer wind speed, 100 m")
        num("Weibull shape k", "k", 1.2, 4.0, 0.05, where=d, help="Global Wind Atlas. High k: steady wind")
        num("Air density, kg/m³", "rho", 0.80, 1.35, 0.01, where=c, help="Hot and high places have lighter air")
        num("Strongest wind in 50 years, m/s (0 = not known)", "v50", 0.0, 80.0, 0.5, where=d, help="10 minute mean at hub height. It decides the class together with the mean speed")
        st.selectbox("Land or sea?", list(SETTING), key="wt_setting")
        if SETTING[S["wt_setting"]][0] == "sea":
            num("Water depth, m", "depth", 5.0, 1000.0, 5.0)
        st.text_area("Why this place?", key="wt_why", height=70)
    with b:
        st.subheader("Its wind")
        U = E.at_height(V["speed"], V["hub"], PLACE["shear"])
        x = np.arange(0.5, 26, 1.0); f = E.often(V["speed"], V["k"], x, 1.0)
        fig = go.Figure(go.Bar(x=x, y=f * 8760, marker_color=TEAL, name="hours"))
        fig.add_vline(x=V["speed"], line=dict(color=ORANGE, dash="dash"), annotation_text="mean")
        fig.update_xaxes(title="wind speed at 100 m, m/s"); fig.update_yaxes(title="hours in one year")
        chart(fig, 300)
        e3 = f * x ** 3
        fig = go.Figure(go.Bar(x=x, y=100 * e3 / e3.sum(), marker_color=ORANGE))
        fig.update_xaxes(title="wind speed at 100 m, m/s"); fig.update_yaxes(title="share of the wind energy, %")
        chart(fig, 260)
        dens = 0.5 * V["rho"] * E.weibull_scale(V["speed"], V["k"]) ** 3 * math.gamma(1 + 3 / V["k"])
        c = st.columns(3)
        c[0].metric("Power in the wind", f"{dens:.0f} W/m²")
        c[1].metric(f"At {V['hub']} m", f"{U:.1f} m/s")
        c[2].metric("IEC class", E.wind_class(U, V["v50"] or None))
        box("The strong hours are rare, but they carry most of the energy. The turbine must be right for them, and still work in the many weak hours.")
        if not V["v50"]:
            box("The class here uses only the mean speed. A real project also needs the strongest wind in 50 years. In the Gulf this can come from thunderstorms.", "warn")

# ================================================================ step 2
elif step == STEPS[1]:
    st.subheader("Which type of turbine fits?")
    a, b, c = st.columns(3)
    a.selectbox("Who needs the electricity?", list(USES), key="wt_use")
    num("Distance to the nearest homes, m", "homes", 0, 20000, 100, where=b, help="Rule used here: at least 4 times the tip height for large turbines. Your country has its own rule: look for it")
    num("Highest allowed tip, m (0 = no limit)", "tip", 0, 400, 10, where=c, help="Airports and radar often limit the height")
    L = E.finder(PLACE, USES[S["wt_use"]], near_homes_m=None if SEA else S["wt_homes"], tip_limit=S["wt_tip"] or None, **MONEY)
    good = [o for o in L if o["ok"]]
    if good:
        g = good[0]; r = g["r"]
        st.success(f"**{g['name']}** has the lowest cost of the possible types: {r['lcoe']:.0f} USD/MWh, rotor {r['D']:.0f} m, hub {r['H']:.0f} m, capacity factor {r['cf']:.2f}.")
    else:
        st.warning("No type fits all your conditions. Read the reasons in the table and change the place or a limit.")
    rows = [{"": "✅" if o["ok"] else "❌", "Type": o["name"], "Why not, or for what": o["why"] or o["line"], "Rated power": f"{o['r']['P'] / 1000:g} MW" if o["r"]["P"] >= 1000 else f"{o['r']['P']:g} kW", "W/m²": round(o["r"]["sp"]), "Rotor, m": round(o["r"]["D"]), "Hub, m": o["r"]["H"],
             "Capacity factor": round(o["r"]["cf"], 2), "kWh per m² of rotor": round(o["r"]["per_m2"]), "USD/MWh": round(o["r"]["lcoe"])} for o in L]
    st.dataframe(rows, hide_index=True, width="stretch", height=370, column_config={"": st.column_config.TextColumn(width=30), "Why not, or for what": st.column_config.TextColumn(width=330)})
    if good:
        fig = go.Figure(go.Bar(y=[o["name"] for o in good][::-1], x=[o["r"]["lcoe"] for o in good][::-1], orientation="h", marker_color=TEAL, text=[f"{o['r']['lcoe']:.0f}" for o in good][::-1]))
        fig.update_xaxes(title="cost of electricity, USD/MWh")
        chart(fig, 120 + 45 * len(good))
    st.markdown("#### How the types differ")
    lam = np.linspace(0.2, 14, 120); fig = go.Figure()
    for q, col in (("three", TEAL), ("two", "#8A7B5A"), ("darrieus", ORANGE), ("savonius", "#A8442F")):
        fig.add_scatter(x=lam, y=E.cp_rotor(lam, q), name=KINDS_R[q], line=dict(color=col, width=3))
    fig.add_hline(y=E.BETZ, line=dict(color=GREY, dash="dash"), annotation_text="Betz limit 0.593")
    fig.update_xaxes(title="tip speed ratio"); fig.update_yaxes(title="efficiency of the rotor, Cp", range=[0, 0.65])
    chart(fig, 380)
    with st.expander("How to read this, and how the choice is made"):
        st.markdown("""
- **Horizontal or vertical axis.** Three blades on a horizontal axis take the most energy from the same area. A vertical axis turbine does not need to turn into the wind and its machine stands low, but typical values of Cp are 0.35 to 0.45 (Darrieus) and 0.15 to 0.25 (Savonius), see [this review](https://www.mdpi.com/1996-1073/19/11/2544).
- **Specific power** = rated power for each m² of rotor. Low wind needs a large rotor with a small generator. Strong wind needs the opposite.
- **IEC class** (IEC 61400-1): mean wind at the hub up to 10 m/s (I), 8.5 m/s (II), 7.5 m/s (III).
- **Foundation at sea**: monopile to about 40 m of water, jacket and others to about 60 m, floating in deeper water, see [BOEM](https://www.boem.gov/environment/wind-turbine-foundations-white-paper-final-white-paper).
- The same shape of vertical and horizontal small turbines gets the same price for each kW here. No good price data for vertical ones was found.
""")

# ================================================================ step 3
elif step == STEPS[2]:
    a, b = st.columns([1, 2.1], gap="large")
    with a:
        st.subheader("Your turbine")

        def from_type():
            t = next(t for t in E.TYPES if t[1] == S["wt_type"])
            put(P=int(t[4]), sp=int(t[5]), hub=int(t[6]), kind=t[2], tipv=int(t[7]))
        st.selectbox("Start from a type", [t[1] for t in E.TYPES if (t[3] == "land") != SEA], index=None, placeholder="choose, or type your own values", key="wt_type", on_change=from_type)
        st.selectbox("Rotor", list(KINDS_R), format_func=KINDS_R.get, key="wt_kind")
        num("Rated power, kW", "P", 5, 22000, 100 if V["P"] >= 1500 else 5)
        num("Specific power, W/m²", "sp", 100, 500, 10, help="Small value = large rotor")
        num("Hub height, m", "hub", 10, 200, 5)
        num("Highest tip speed, m/s", "tipv", 30, 110, 1, help="Near homes about 75 to 82 because of noise. At sea 90 to 100")
        with st.expander("Money and losses"):
            num("Interest, %", "rate", 0.0, 20.0, 0.5); num("Life, years", "years", 10, 40, 1)
            num("Price level (1 = USA 2023)", "price", 0.3, 3.0, 0.05); num("Yearly cost, USD/kW (wind farm on land)", "opex", 5.0, 200.0, 1.0)
            num("All losses, % (wind farm on land)", "losses", 0.0, 40.0, 0.5, help="NREL uses 18.8 % for a wind farm on land: wakes, repair, dirt, cables, limits of the grid")
            st.text_input("Where do your prices come from?", key="wt_src")
    V = {q_: S["wt_" + q_] for q_ in DEFAULT}
    MONEY = dict(rate=V["rate"] / 100, years=int(V["years"]), cost_factor=V["price"])
    r = mine(); ld = E.loads(r)
    with b:
        if r["ground"] < min(0.15 * r["D"], 25) or r["ground"] < 5:
            st.error(f"The blade is only {r['ground']:.0f} m above the ground. Take a higher hub or a smaller rotor.")
        c = st.columns(4)
        c[0].metric("Rotor", f"{r['D']:.0f} m"); c[1].metric("Energy, MWh/year", SHOW(r["net"])); c[2].metric("Capacity factor", f"{r['cf']:.2f}"); c[3].metric("Cost, USD/MWh", f"{r['lcoe']:.0f}")
        c = st.columns(4)
        c[0].metric("Tip height", f"{r['tip']:.0f} m"); c[1].metric("Wind at the hub", f"{r['U']:.1f} m/s"); c[2].metric("IEC class", r["need"]); c[3].metric("Invest, USD/kW", SHOW(r["capex_kW"]))
        t1, t2, t3, t4 = st.tabs(["Power and energy", "Blade", "Loads", "Cost"])
        with t1:
            fig = go.Figure()
            fig.add_scatter(x=E.V, y=r["curve"]["P"], name="steady wind", line=dict(color=GREY, dash="dot"))
            fig.add_scatter(x=E.V, y=r["smooth"], name="with turbulence", line=dict(color=TEAL, width=3))
            fig.update_xaxes(title="wind speed at the hub, m/s", range=[0, 27]); fig.update_yaxes(title="power, kW")
            chart(fig, 320)
            en = r["often"] * r["smooth"] * 8.76
            fig = go.Figure(go.Bar(x=E.V, y=en, marker_color=ORANGE)); fig.update_xaxes(title="wind speed at the hub, m/s", range=[0, 27]); fig.update_yaxes(title="MWh a year, before losses")
            chart(fig, 260)
            st.caption(f"Rated power from {r['v_rated']:.1f} m/s. {100 * r['often'][r['smooth'] <= 0.001 * r['P']].sum():.0f} % of the year without power, {100 * r['often'][r['smooth'] >= 0.99 * r['P']].sum():.0f} % at full power.")
        with t2:
            if E.ROTORS[r["kind"]]["vert"]:
                st.info("The blade calculation is for a horizontal axis.")
            else:
                q = E.ROTORS[r["kind"]]; bl = E.blade(r["D"], q["lam"], q["B"])
                fig = go.Figure(go.Scatter(x=np.r_[bl["r"], bl["r"][::-1]], y=np.r_[0.7 * bl["chord"], -0.3 * bl["chord"][::-1]], fill="toself", line=dict(color=TEAL)))
                fig.update_xaxes(title="distance from the axis, m"); fig.update_yaxes(title="m", scaleanchor="x", scaleratio=2)
                chart(fig, 230)
                fig = go.Figure(go.Scatter(x=bl["r"], y=bl["twist"], line=dict(color=ORANGE, width=3))); fig.update_xaxes(title="distance from the axis, m"); fig.update_yaxes(title="twist, degrees")
                chart(fig, 240)
                be = E.bem(bl, q["lam"])
                st.markdown(f"Length **{r['D'] / 2:.0f} m**, widest part **{bl['chord'].max():.1f} m**. The blade element method gives a best Cp of **{be['cp']:.2f}** at tip speed ratio {q['lam']:g}.")
                st.caption("Best shape with wake rotation, cut near the hub at 4.5 % of the diameter. Teaching airfoil, not a real one.")
        with t3:
            fig = go.Figure(go.Scatter(x=E.V, y=ld["T"], line=dict(color=TEAL, width=3))); fig.update_xaxes(title="wind speed at the hub, m/s", range=[0, 27]); fig.update_yaxes(title="push on the rotor, kN")
            chart(fig, 300)
            st.dataframe([{"Load": "Largest push of the wind on the rotor", "Value": f"{ld['thrust']:.0f} kN at {ld['v_thrust']:.1f} m/s"}, {"Load": "Moment at the foot of the tower", "Value": f"{ld['base']:.1f} MNm"},
                          {"Load": "Bending moment at the root of one blade", "Value": f"{ld['flap']:.1f} MNm"}, {"Load": "Turns per minute, highest", "Value": f"{ld['rpm']:.1f}"}, {"Load": "Torque of the main shaft at full power", "Value": f"{ld['torque']:.2f} MNm"},
                          {"Load": "Rhythm of the rotor (1P)", "Value": f"{ld['f1'][0]:.2f} to {ld['f1'][1]:.2f} Hz"}, {"Load": "Rhythm of the blades (3P or 2P)", "Value": f"{ld['f3'][0]:.2f} to {ld['f3'][1]:.2f} Hz"}], hide_index=True, width="stretch")
            st.caption("Normal operation only. Storms, faults and fatigue decide the real design. The tower must not have its own rhythm inside these two ranges, or the control must pass quickly.")
        with t4:
            p = sorted(r["parts"].items(), key=lambda q: q[1]); fig = go.Figure(go.Bar(y=[{"soft": "finance, reserve"}.get(n, n.replace("_", " ")) for n, _ in p], x=[x / r["P"] for _, x in p], orientation="h", marker_color=TEAL))
            fig.update_xaxes(title="USD/kW"); chart(fig, 300)
            st.markdown(f"Investment **{r['capex'] / 1e6:.1f} million USD** for one turbine with its share of the farm, and **{SHOW(r['opex'])} USD** each year.")
            st.caption("Level: NREL, Cost of Wind Energy Review, 2024 Edition (docs.nlr.gov/docs/fy25osti/91775.pdf). Growth with size: NREL/TP-500-40566 (2006). Stronger classes cost more: teaching value. Use prices of your country in an article.")

# ================================================================ step 4
elif step == STEPS[3]:
    st.subheader("The best size for this wind")
    small = V["P"] < 1500
    sps = tuple(range(120, 461, 20)); top = 60 if small else 180
    hubs = tuple(range(20, 61, 5)) if small else tuple(range(80, 181, 10))
    gap = 5.0 if small else 25.0
    A = scan(STAMP, tuple(PLACE.items()), V["P"], sps, hubs, V["kind"], V["tipv"], V["tip"], gap, tuple(money(V["P"]).items()))
    if np.isnan(A).all():
        st.warning("No rotor and tower fits your limits. Change the rated power or the highest tip in step 2."); st.stop()
    i, j = np.unravel_index(np.nanargmin(A), A.shape); bs, bh = sps[j], hubs[i]
    me, best = mine(), mine(sp=bs, hub=bh)
    c = st.columns(4)
    c[0].metric("Best specific power", f"{bs} W/m²"); c[1].metric("Rotor and hub", f"{best['D']:.0f} m, {bh} m"); c[2].metric("Lowest cost", f"{best['lcoe']:.1f} USD/MWh"); c[3].metric("Your turbine", f"{me['lcoe']:.1f} USD/MWh", f"{100 * (me['lcoe'] / best['lcoe'] - 1):+.1f} %", delta_color="inverse")
    fig = go.Figure(go.Contour(x=sps, y=hubs, z=A, colorscale="Viridis", reversescale=True, ncontours=18, colorbar=dict(title="USD/MWh")))
    fig.add_scatter(x=[bs], y=[bh], mode="markers", marker=dict(symbol="star", size=20, color=ORANGE), name="best"); fig.add_scatter(x=[V["sp"]], y=[V["hub"]], mode="markers", marker=dict(size=13, color="white", line=dict(color=INK, width=2)), name="yours")
    fig.update_xaxes(title="specific power, W/m² (left: large rotor)"); fig.update_yaxes(title="hub height, m")
    chart(fig, 430)
    near = A < 1.02 * np.nanmin(A)
    st.markdown(f"**{near.sum()} of {np.isfinite(A).sum()} designs** are within 2 % of the best one: from {sps[np.where(near.any(0))[0][0]]} to {sps[np.where(near.any(0))[0][-1]]} W/m². So other reasons can decide: transport, noise, height limits, value for the grid.")
    if small:
        st.caption("Small turbines: only the price of three sizes is known (NREL). How the price grows with rotor and tower is a rough teaching value.")
    st.button("Take the best design as my turbine", on_click=lambda: put(sp=int(bs), hub=int(bh)), type="primary")
    st.markdown("---")
    st.subheader("Another wind, another turbine")

    @st.cache_data(show_spinner="Searching for each wind speed ...", max_entries=30)
    def by_wind(stamp, place, P, kind, tipv, tip, gap, hubs, extra):
        out = []
        for u in np.arange(4.5, 10.6, 0.5):
            q = dict(place, speed=float(u)); q["v50"] = None
            a = scan(stamp, tuple(q.items()), P, tuple(range(120, 461, 20)), hubs, kind, tipv, tip, gap, extra)
            if np.isnan(a).all(): continue
            i, j = np.unravel_index(np.nanargmin(a), a.shape); s = range(120, 461, 20)[j]; D = math.sqrt(4 * P * 1000 / (math.pi * s)); r = E.turbine(q, float(P), D, float(hubs[i]), kind, tip_max=float(tipv), **dict(extra))
            out.append({"Wind at 100 m, m/s": float(u), "Class": r["need"], "Best W/m²": s, "Rotor, m": round(D), "Hub, m": hubs[i], "Capacity factor": round(r["cf"], 2), "USD/MWh": round(r["lcoe"], 1)})
        return out
    T = by_wind(STAMP, tuple(PLACE.items()), V["P"], V["kind"], V["tipv"], V["tip"], gap, hubs, tuple(money(V["P"]).items())); S["wt_table"] = T
    a, b = st.columns([1.2, 1], gap="large")
    with a:
        fig = go.Figure(go.Scatter(x=[t["Wind at 100 m, m/s"] for t in T], y=[t["Best W/m²"] for t in T], mode="lines+markers", line=dict(color=TEAL, width=3)))
        fig.add_vline(x=V["speed"], line=dict(color=ORANGE, dash="dash"), annotation_text="your place")
        fig.update_xaxes(title="mean wind speed at 100 m, m/s"); fig.update_yaxes(title="best specific power, W/m²"); chart(fig, 380)
    b.dataframe(T, hide_index=True, width="stretch", height=400)
    st.markdown("---")
    st.subheader("Published turbines in your wind")
    lib = []
    for t in E.LIB["turbines"]:
        if (t["where"] == "small") != small: continue
        h = V["hub"]; r = E.turbine(PLACE, t["P"], t["D"], float(h), own_curve=(np.array(t["v"]), np.array(t["p"])), **money(t["P"]))
        lib.append({"Turbine": t["name"], "Kind": t["kind"], "Made for": {"land": "land", "sea": "sea", "small": "small use"}[t["where"]], "W/m²": round(r["sp"]), "Capacity factor": round(r["cf"], 3), "kWh per m² of rotor": round(r["per_m2"])})
    lib.sort(key=lambda q: -q["Capacity factor"]); S["wt_lib"] = lib
    st.dataframe(lib, hide_index=True, width="stretch")
    st.caption(f"All at a hub height of {V['hub']} m, corrected for your air density. Power curves: NREL turbine-models (BSD 3-Clause). Some are old or only studies: ask a manufacturer for a real project.")

# ================================================================ step 5: studies
elif step == STEPS[4]:
    st.subheader("Studies for your article")
    st.markdown("Change one or more values and see what happens to **your turbine of step 3**. Every run becomes a case with its own picture, table and downloads. All cases also go into your files in step 6.")
    BIG = V["P"] >= 1500 and not SEA
    X = {"speed": ("Mean wind speed at 100 m, m/s", 3.0, 13.0, max(3.0, V["speed"] - 1.5), min(13.0, V["speed"] + 1.5)), "k": ("Weibull shape k", 1.2, 4.0, 1.6, 3.2), "sp": ("Specific power, W/m²", 100.0, 500.0, 140.0, 440.0),
         "hub": ("Hub height, m", 10.0, 200.0, 20.0 if not BIG and not SEA else 90.0, 60.0 if not BIG and not SEA else 170.0), "P": ("Rated power, kW", 5.0, 22000.0, 0.6 * V["P"], min(22000.0, 1.6 * V["P"])), "tipv": ("Highest tip speed, m/s", 30.0, 110.0, 60.0, 100.0),
         "rate": ("Interest, %", 0.0, 20.0, 3.0, 11.0), "years": ("Life, years", 10.0, 40.0, 15.0, 35.0), "price": ("Price level (1 = USA 2023)", 0.3, 3.0, 0.6, 1.4)}
    if BIG:
        X |= {"losses": ("All losses, %", 0.0, 40.0, 10.0, 26.0), "opex": ("Yearly cost, USD/kW", 5.0, 200.0, 25.0, 70.0)}
    Y = {"lcoe": ("Cost of electricity, USD/MWh", lambda r: r["lcoe"]), "cf": ("Capacity factor", lambda r: r["cf"]), "net": ("Energy, MWh a year", lambda r: r["net"]), "capex_kW": ("Investment, USD/kW", lambda r: r["capex_kW"]),
         "per_m2": ("Energy for each m² of rotor, kWh", lambda r: r["per_m2"]), "D": ("Rotor diameter, m", lambda r: r["D"]), "sp": ("Specific power, W/m²", lambda r: r["sp"]), "hub": ("Hub height, m", lambda r: r["H"]), "thrust": ("Largest push on the rotor, kN", lambda r: E.loads(r)["thrust"])}
    C = S.setdefault("wt_cases", [])

    def calc(v, best=False, cls=None):
        """one turbine with the values v; best: the cheapest rotor and tower for these values. None: the blade is too near to the ground or the tip is too high"""
        pl = place_of(v); k = dict(rate=v["rate"] / 100, years=v["years"], cost_factor=v["price"])
        if v["P"] >= 1500 and pl["where"] == "land":
            k |= dict(losses=v["losses"] / 100, opex=v["opex"])
        if best:
            sps = tuple(range(120, 461, 20)); hubs = tuple(range(20, 61, 5)) if v["P"] < 1500 else tuple(range(80, 181, 10))
            a = scan(STAMP, tuple(pl.items()), v["P"], sps, hubs, v["kind"], v["tipv"], v["tip"], 5.0 if v["P"] < 1500 else 25.0, tuple(k.items()))
            if np.isnan(a).all():
                return None
            i, j = np.unravel_index(np.nanargmin(a), a.shape); v = {**v, "sp": sps[j], "hub": hubs[i]}
        D = math.sqrt(4 * v["P"] * 1000 / (math.pi * v["sp"]))
        if v["hub"] - D / 2 < max(5, min(0.15 * D, 25)) or (v["tip"] and v["hub"] + D / 2 > v["tip"]):
            return None
        return E.turbine(pl, float(v["P"]), D, float(v["hub"]), v["kind"], tip_max=float(v["tipv"]), cls=cls, **k)

    def row(r):
        return {q: (None if r is None else float(f(r))) for q, (_, f) in Y.items()}

    def add(name, kind, note, rows, **more):
        n = S["wt_case_no"] = S.get("wt_case_no", 0) + 1
        me = mine(); C.append(dict(id=n, names={q: v[0] for q, v in Y.items()}, xn=X[more["x"]][0] if more.get("x") else "", yn=X[more["y"]][0] if more.get("y") else "", name=name, kind=kind, note=note, rows=rows, base=f"{V['P']} kW, {V['sp']} W/m², hub {V['hub']} m, wind {V['speed']:g} m/s, k {V['k']:g}", lcoe0=me["lcoe"], **more)); S["wt_open"] = n

    def run_curve(x, xs, y=None, ys=(None,), best=False, show=("lcoe", "cf")):
        rows = []
        for b_ in ys:
            for a_ in xs:
                v = {**V, x: a_, **({y: b_} if y else {})}; rows.append({"x": float(a_), "y": b_, **row(calc(v, best))})
        t = f"{X[x][0].split(',')[0]}" + (f" and {X[y][0].split(',')[0].lower()}" if y else "") + (", best rotor and tower at each point" if best else "")
        add(t, "curve", "At each point the cheapest rotor and tower are searched again." if best else "All other values stay as in step 3.", rows, x=x, y=y, best=best, show=list(show), now=float(V[x]))

    def run_map(x, xs, y, ys, z="lcoe"):
        rows = [{"x": float(a_), "y": float(b_), **row(calc({**V, x: a_, y: b_}))} for b_ in ys for a_ in xs]
        add(f"Map: {X[x][0].split(',')[0].lower()} and {X[y][0].split(',')[0].lower()}", "map", "White: not possible, the blade is too near to the ground or the tip is too high.", rows, x=x, y=y, show=[z], now=float(V[x]), nowy=float(V[y]))

    def run_types(us):
        rows = []
        for u in us:
            for t in E.TYPES:
                if t[3] != "land" or t[4] < 1500: continue
                pl = dict(PLACE, speed=float(u), where="land", v50=None); D = math.sqrt(4 * t[4] * 1000 / (math.pi * t[5])); k = dict(MONEY, losses=V["losses"] / 100, opex=V["opex"])
                r = E.turbine(pl, t[4], D, t[6], t[2], tip_max=t[7], **k); lim = {"low": 7.5, "medium": 8.5, "high": 10.0}[t[0]]
                rows.append({"x": float(u), "y": t[1], **row(r if r["U"] <= lim else None)})
        add("Which type for which wind?", "types", "Three turbines with the same generator of 4 500 kW. A line stops where the mean wind at the hub is above the class of the turbine.", rows, x="speed", y=None, show=["lcoe", "cf"], now=float(V["speed"]))

    def sens_rows():
        d = {"speed": 0.5, "k": 0.3, "sp": 40, "hub": 10, "losses": 5.0, "opex": 0.25 * V["opex"], "rate": 2.0, "years": 5, "price": 0.3 * V["price"], "tipv": 7}
        return [{"Use": True, "Value": X[q][0], "Now": round(float(V[q]), 2), "Smaller": round(max(X[q][1], V[q] - e_), 2), "Larger": round(min(X[q][2], V[q] + e_), 2), "_k": q} for q, e_ in d.items() if q in X]

    def run_sens(T):
        b0 = calc(V); rows = []
        for q in T:
            lo, hi = calc({**V, q["_k"]: q["Smaller"]}), calc({**V, q["_k"]: q["Larger"]})
            rows.append({"Value": q["Value"], "Now": q["Now"], "Smaller": q["Smaller"], "Larger": q["Larger"], "lcoe_lo": lo and lo["lcoe"], "lcoe_hi": hi and hi["lcoe"], "net_lo": lo and lo["net"], "net_hi": hi and hi["net"]})
        rows.sort(key=lambda r: -max(abs((r[q] or b0["lcoe"]) - b0["lcoe"]) for q in ("lcoe_lo", "lcoe_hi")))
        add("What matters most?", "sens", "One value changes, all others stay. The limits decide the length of the bars. No bar: almost no change, or this value is not possible (see the numbers).", rows, lcoe_b=b0["lcoe"], net_b=b0["net"], show=["lcoe"])

    def run_unc(R, wind_err, src, n=4000):
        b0 = calc(V); g = np.random.default_rng(526)
        sd = 1.2533 * wind_err / 100                                        # mean absolute error -> standard deviation of a normal distribution
        u = np.clip(V["speed"] * (1 + sd * g.standard_normal(n)), 3.0, 13.0); grid = np.linspace(2.9, 13.1, 52)
        G = [E.turbine(dict(PLACE, speed=float(a_)), float(V["P"]), b0["D"], float(V["hub"]), V["kind"], tip_max=float(V["tipv"]), cls=b0["cls"], losses=0.0)["gross"] for a_ in grid]
        tri = lambda q, mid: g.triangular(mid + R[q][0], mid, mid + R[q][1], n) if R[q][1] > R[q][0] and R[q][0] <= 0 <= R[q][1] else np.full(n, float(mid))
        loss0 = 100 * (1 - b0["net"] / b0["gross"]); loss = np.clip(tri("losses", loss0), 0, 90) / 100; capex = b0["capex"] * (1 + tri("capex", 0) / 100); ox = b0["opex"] * (1 + tri("opex", 0) / 100); i = np.clip(tri("rate", V["rate"]), 0.01, 40) / 100
        net = np.interp(u, grid, G) * (1 - loss); crf = i / (1 - (1 + i) ** -V["years"]); L = (crf * capex + ox) / net
        q = lambda a_, p_: float(np.percentile(a_, p_))
        rows = [{"Result": "Energy, MWh a year", "P90 (careful)": q(net, 10), "P50 (middle)": q(net, 50), "P10 (lucky)": q(net, 90), "Step 3": b0["net"]}, {"Result": "Cost of electricity, USD/MWh", "P90 (careful)": q(L, 90), "P50 (middle)": q(L, 50), "P10 (lucky)": q(L, 10), "Step 3": b0["lcoe"]}]
        add(f"How sure is it? {src}", "unc", f"{n} random cases. Typical error of the wind speed: {wind_err:g} %. The turbine stays the same. The highest 2 % of the costs are not drawn.", rows, hist_net=np.histogram(net, 40), hist_lcoe=np.histogram(L[L <= np.percentile(L, 98)], 40), show=["lcoe"])

    KINDS5 = ["One value", "Map of two values", "Which type for which wind?", "What matters most?", "How sure is it?", "Set for an article"]
    kd = st.segmented_control("Kind of study", KINDS5, default=KINDS5[0], key="wt_kind5") or KINDS5[0]
    nm = lambda q: X[q][0]

    def rng(q, tag, n0, where):
        lo = where[0].number_input("from", X[q][1], X[q][2], float(X[q][3]), key=f"wt_lo_{tag}{q}"); hi = where[1].number_input("to", X[q][1], X[q][2], float(X[q][4]), key=f"wt_hi_{tag}{q}"); n = where[2].number_input("points", 3, 31, n0, key=f"wt_n_{tag}")
        if hi <= lo:
            st.error("The first value must be smaller than the last value."); st.stop()
        return np.linspace(lo, hi, int(n))
    first = len(C)
    if kd == KINDS5[0]:
        c = st.columns([2, 1, 1, 1]); x = c[0].selectbox("Value to change", list(X), format_func=nm, key="wt_cx"); xs = rng(x, "c", 16, c[1:])
        c = st.columns([2, 3]); y = c[0].selectbox("Second value (more curves)", ["none"] + [q for q in X if q != x], format_func=lambda q: "none" if q == "none" else nm(q), key="wt_cy")
        ys = c[1].text_input("Values of the second value, up to 5, with a space between them", key=f"wt_cys_{y}", placeholder="for example 180 260 340", disabled=y == "none")
        best = st.checkbox("Search the best rotor and tower at each point", key="wt_cbest", disabled=x in ("sp", "hub") or y in ("sp", "hub"), help="A fair comparison: another wind or another price needs another turbine.") and not {x, y} & {"sp", "hub"}
        L_ = [None]
        if y != "none":
            try:
                L_ = [float(q) for q in ys.replace(",", " ").split()][:5]
            except ValueError:
                st.error("Write numbers with a space between them."); L_ = []
            if any(not X[y][1] <= q <= X[y][2] for q in L_):
                st.error(f"{nm(y)}: write numbers between {X[y][1]:g} and {X[y][2]:g}."); L_ = []
        if st.button("Run the study", type="primary", disabled=not L_):
            with st.spinner("Calculating ..."):
                run_curve(x, xs, None if y == "none" else y, L_, best)
    elif kd == KINDS5[1]:
        c = st.columns([2, 1, 1, 1]); x = c[0].selectbox("Horizontal axis", list(X), format_func=nm, key="wt_mx", index=list(X).index("speed")); xs = rng(x, "m", 16, c[1:])
        c = st.columns([2, 1, 1, 1]); q = [q for q in X if q != x]; y = c[0].selectbox("Vertical axis", q, format_func=nm, key="wt_my", index=q.index("sp") if "sp" in q else 0); ys = rng(y, "n", 16, c[1:])
        z = st.selectbox("Result", ["lcoe", "cf", "net", "capex_kW", "per_m2", "thrust"], format_func=lambda q: Y[q][0], key="wt_mz")
        if st.button("Run the study", type="primary"):
            with st.spinner("Calculating ..."):
                run_map(x, xs, y, ys, z)
    elif kd == KINDS5[2]:
        if SEA:
            st.info("This study is for wind farms on land. Choose a place on land in step 1.")
        st.markdown("The large rotor, the medium turbine and the small rotor of step 2 in every wind from 5 to 10 m/s, with your air density, shape k, money and losses.")
        if st.button("Run the study", type="primary", disabled=SEA):
            run_types(np.linspace(5, 10, 21))
    elif kd == KINDS5[3]:
        st.markdown("Each value goes a little down and a little up, one at a time. The longest bars show what you must know well. **Set realistic limits for your place.**")
        T = sens_rows()
        t = st.data_editor(pd.DataFrame(T).drop(columns="_k"), hide_index=True, width="stretch", disabled=["Value", "Now"], key="wt_sens_" + str(abs(hash(json.dumps([V[q["_k"]] for q in T])))))
        use = [{**q, "Smaller": float(np.clip(a, *X[q["_k"]][1:3])), "Larger": float(np.clip(b, *X[q["_k"]][1:3]))} for q, u, a, b in zip(T, t["Use"], t["Smaller"], t["Larger"]) if u and a == a and b == b]
        if st.button("Run the study", type="primary", disabled=not use):
            run_sens(use)
    SRC = {"Only the wind atlas": 14.0, "Own measurement on the site": 4.0}
    R0 = {"losses": (-4.0, 8.0), "capex": (-20.0, 30.0), "opex": (-20.0, 40.0), "rate": (-1.5, 2.0)}
    if kd == KINDS5[4]:
        st.markdown("4 000 random cases. The result is not one number but a range. **P90** of the energy is the careful value: in 90 of 100 cases the energy is higher.")
        c = st.columns(2); src = c[0].selectbox("Where does your wind speed come from?", list(SRC), key="wt_usrc"); err = c[1].number_input("Typical error of the mean wind speed, %", 0.0, 30.0, SRC[src], 0.5, key=f"wt_uerr_{src}")
        st.caption("14 % is the mean absolute error of the Global Wind Atlas 3 at 35 measured places in six countries, as reported in wes.copernicus.org/articles/10/1551/2025. The course uses version 4: no such number was found for it. 4 % and all ranges below are teaching values without a source.")
        t = st.data_editor(pd.DataFrame([{"Uncertain value": n_, "Lowest": R0[q][0], "Highest": R0[q][1]} for q, n_ in (("losses", "Losses, change in points of %"), ("capex", "Investment, change in %"), ("opex", "Yearly cost, change in %"), ("rate", "Interest, change in points of %"))]), hide_index=True, width="stretch", disabled=["Uncertain value"], key="wt_unc")
        if st.button("Run the study", type="primary"):
            run_unc({q: (float(a or 0), float(b or 0)) for q, a, b in zip(R0, t["Lowest"], t["Highest"])}, err, src)
    if kd == KINDS5[5]:
        SETS = {"Cost and capacity factor against wind speed": lambda: run_curve("speed", np.linspace(X["speed"][3], X["speed"][4], 16)), "Best turbine against wind speed": lambda: run_curve("speed", np.arange(5, 10.1, 0.5), best=True, show=("sp", "D", "lcoe")),
                "Rotor size with three towers": lambda: run_curve("sp", np.linspace(140, 440, 16), "hub", [max(10, V["hub"] - 20), V["hub"], min(200, V["hub"] + 20)], show=("lcoe",)),
                "Map of wind speed and rotor size": lambda: run_map("speed", np.linspace(X["speed"][3], X["speed"][4], 16), "sp", np.linspace(140, 440, 16)), "Which type for which wind?": lambda: run_types(np.linspace(5, 10, 21)), "What matters most?": lambda: run_sens(sens_rows()),
                "How sure, only with the wind atlas": lambda: run_unc(R0, 14.0, "Only the wind atlas"), "How sure, with an own measurement": lambda: run_unc(R0, 4.0, "Own measurement on the site")}
        if not BIG:
            SETS.pop("Which type for which wind?")
        st.markdown("Ready studies around **your** turbine. Run them, then keep the two or three that answer your research question. **An article with all of them has no focus.**")
        pick = st.multiselect("Studies", list(SETS), default=list(SETS), key="wt_set")
        if st.button("Run all chosen studies", type="primary", disabled=not pick):
            bar = st.progress(0.0)
            for i, q in enumerate(pick):
                bar.progress(i / len(pick), f"{i + 1} of {len(pick)}: {q} ..."); SETS[q]()
            bar.empty(); S["wt_open"] = C[first]["id"]
    if not C:
        st.caption("No cases yet.")
    else:
        st.markdown("---"); st.subheader(f"My cases ({len(C)})")
        ids = [q["id"] for q in C]
        if S.get("wt_open") not in ids:
            S["wt_open"] = ids[-1]
        a, b, d = st.columns([5, 1, 1], vertical_alignment="bottom")
        cid = a.selectbox("Open a case", ids, format_func=lambda q: f"{ids.index(q) + 1}. {C[ids.index(q)]['name']}", key="wt_open"); c = C[ids.index(cid)]
        b.button("Delete it", width="stretch", on_click=lambda: S.update(wt_cases=[q for q in C if q["id"] != cid])); d.button("Delete all", width="stretch", on_click=lambda: S.update(wt_cases=[]))
        if c["kind"] in ("curve", "types"):
            c["show"] = st.multiselect("Results to draw", list(Y), default=c["show"], format_func=lambda q: Y[q][0], key=f"wt_show_{cid}") or c["show"]
        data = case_files(json.dumps(c, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))
        cols = st.columns(2, gap="large") if len(data) > 2 else [st.container()]
        P_ = [q for q in data if q.endswith(".png")]
        for i, q in enumerate(P_):
            with cols[i % len(cols)]:
                st.image(data[q], width="stretch" if len(P_) > 1 else 820)
                st.download_button("This picture (PNG, 300 dpi)", data[q], q, "image/png", key=f"wt_dp_{cid}_{i}", icon="⬇️", on_click="ignore")
        st.caption(f"Turbine: {c['base']}. {c['note']}")
        if c["kind"] == "sens" and c["rows"]:
            r = c["rows"][0]; st.markdown(f"**{r['Value'].split(',')[0]}** matters most inside your limits.")
        if c["kind"] == "unc":
            r = c["rows"]; st.markdown(f"Energy: P50 **{SHOW(r[0]['P50 (middle)'])}** and P90 **{SHOW(r[0]['P90 (careful)'])} MWh a year**. Cost: from **{r[1]['P10 (lucky)']:.0f}** (P10) to **{r[1]['P90 (careful)']:.0f} USD/MWh** (P90).")
            st.caption("For the cost, P90 is the high value: in 90 of 100 cases the electricity is cheaper.")
        T = case_table(c)
        with st.expander("The numbers"):
            st.dataframe(T, hide_index=True, width="stretch")
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as w:
            for q, v in data.items(): w.writestr(q, v)
        a, b = st.columns(2)
        a.download_button("This case (ZIP: pictures and table)", z.getvalue(), f"{slug(c['name'])}.zip", "application/zip", type="primary", icon="⬇️", width="stretch", key=f"wt_dz_{cid}", on_click="ignore")
        b.download_button("Numbers (CSV)", data[[q for q in data if q.endswith(".csv")][0]], f"{slug(c['name'])}.csv", "text/csv", icon="⬇️", width="stretch", key=f"wt_dc_{cid}", on_click="ignore")
        st.markdown("**Stop and think.** Where is the best point? How steep is the curve next to it? Which physical reason makes the curve turn? Would the answer be the same in another country?")
        if c["kind"] in ("curve", "map") and "speed" in (c.get("x"), c.get("y")):
            st.caption("Small steps in the curve of the cost come from the IEC class: above a mean wind of 7.5 and 8.5 m/s at the hub the turbine must be stronger and costs more.")

# ================================================================ step 6
else:
    st.subheader("Download your design")
    r = mine(); ld = E.loads(r)
    st.text_area("Which turbine do you choose, and why? (it goes into your files)", key="wt_choice", height=90)
    st.checkbox("I have read that this is a first design with simple models, and I will say so in my article.", key="wt_agree")
    if not S["wt_agree"]:
        st.stop()
    if len(S["wt_choice"].strip()) < 30:
        st.info("Write two sentences about your choice first."); st.stop()
    flat = {"Latitude": V["lat"], "Longitude": V["lon"], "Mean wind speed at 100 m, m/s": V["speed"], "Weibull k": V["k"], "Air density, kg/m3": V["rho"], "Land or sea": V["setting"], "Rotor type": KINDS_R[V["kind"]], "Rated power, kW": V["P"], "Specific power, W/m2": V["sp"],
            "Rotor diameter, m": round(r["D"], 1), "Hub height, m": V["hub"], "Wind at the hub, m/s": round(r["U"], 2), "IEC class needed (mean speed)": r["need"], "Rated wind speed, m/s": r["v_rated"], "Net energy, MWh/year": round(r["net"]), "Capacity factor": round(r["cf"], 3),
            "Energy per rotor area, kWh/m2": round(r["per_m2"]), "Investment, USD": round(r["capex"]), "Investment, USD/kW": round(r["capex_kW"]), "Yearly cost, USD": round(r["opex"]), "Interest, %": V["rate"], "Life, years": V["years"], "Cost of electricity, USD/MWh": round(r["lcoe"], 1),
            "Largest thrust, kN": round(ld["thrust"]), "Tower foot moment, MNm": round(ld["base"], 1), "Rotor speed, 1/min": round(ld["rpm"], 1), "Why this place": V["why"], "Choice": S["wt_choice"], "Source of prices": V["src"] or "NREL reference values of the app", "Note": NOTE, "Made with": "MEC 526 Wind turbine designer, Dr. Muhammad Saeed, saeed.aarib@gmail.com"}
    st.dataframe([{"Value": k, "Result": str(v)} for k, v in flat.items()], hide_index=True, width="stretch", height=420)

    @st.cache_data(show_spinner="Making your files ...", max_entries=20)
    def pack(stamp, flat_js, table, lib, cases_js):
        flat = json.loads(flat_js); b = io.BytesIO(); x = io.BytesIO()
        with pd.ExcelWriter(x, engine="openpyxl") as w:
            pd.DataFrame([{"Value": k, "Result": v} for k, v in flat.items()]).to_excel(w, sheet_name="Design", index=False)
            pd.DataFrame({"Wind at the hub, m/s": E.V, "Power, kW": r["smooth"], "Hours a year": r["often"] * 8760, "Thrust, kN": ld["T"], "Cp": r["curve"]["cp"], "Turns per minute": r["curve"]["rpm"]}).to_excel(w, sheet_name="Power curve", index=False)
            pd.DataFrame([{"Part": k.replace("_", " "), "USD": round(v)} for k, v in r["parts"].items()]).to_excel(w, sheet_name="Investment", index=False)
            if not E.ROTORS[r["kind"]]["vert"]:
                q = E.ROTORS[r["kind"]]; bl = E.blade(r["D"], q["lam"], q["B"])
                pd.DataFrame({"Radius, m": bl["r"], "Chord, m": bl["chord"], "Twist, degrees": bl["twist"]}).to_excel(w, sheet_name="Blade", index=False)
            if table: pd.DataFrame(table).to_excel(w, sheet_name="Best by wind", index=False)
            if lib: pd.DataFrame(lib).to_excel(w, sheet_name="Published turbines", index=False)
            for ws in w.book.worksheets:
                for col in ws.columns:
                    ws.column_dimensions[col[0].column_letter].width = min(60, max(len(str(c.value or "")) for c in col) + 2)
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("wind_turbine_design.xlsx", x.getvalue()); z.writestr("wind_turbine_design.json", json.dumps(flat, indent=1, ensure_ascii=False))

            def d1(a, f):
                a.plot(E.V, r["smooth"], color=TEAL, lw=2); a.set(xlabel="Wind speed at hub height, m/s", ylabel="Power, kW", xlim=(0, 27)); g = a.twinx(); g.bar(E.V, r["often"] * 8760, width=.45, color=ORANGE, alpha=.35); g.set_ylabel("Hours in one year")
            z.writestr("figure_power_curve.png", png(d1))
            if table:
                z.writestr("figure_best_turbine_by_wind.png", png(lambda a, f: (a.plot([t["Wind at 100 m, m/s"] for t in table], [t["Best W/m²"] for t in table], "o-", color=TEAL, lw=2), a.set(xlabel="Mean wind speed at 100 m, m/s", ylabel="Best specific power, W/m²"))))
            for i, c in enumerate(json.loads(cases_js)):
                for q, v in case_files(json.dumps(c)).items():
                    z.writestr(f"studies/{i + 1:02d}_{q}", v)
            z.writestr("READ_ME.txt", f"{NOTE}\nSources: Global Wind Atlas 4 (wind of the UAE examples), NREL Cost of Wind Energy Review 2024 Edition, NREL/TP-500-40566, NREL turbine-models (BSD 3-Clause), IEC 61400-1. Error of the wind atlas (version 3): Wind Energy Science 10, 1551 (2025).\nWrite every caption in your own words, and name the source of your prices.\n")
        return b.getvalue()
    data = pack(STAMP, json.dumps(flat, default=float), S.get("wt_table"), S.get("wt_lib"), json.dumps(S.get("wt_cases", []), default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o)))
    st.download_button("Download my design (ZIP: Excel, pictures, JSON)", data, file_name="my_wind_turbine.zip", mime="application/zip", type="primary", icon="⬇️")
    if not S.get("wt_table"):
        st.info("Open step 4 once: then the best design for each wind speed and the published turbines are also in your files.")
st.caption(NOTE + " Best sites and turbines from this page are a start, not a decision.")
