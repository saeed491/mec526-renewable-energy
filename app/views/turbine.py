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
    "Al Sila area, UAE (class example)": (24.02, 51.76, 6.3, 2.5, 1.15, "Open land", 0), "Delma Island, UAE": (24.49, 52.31, 5.8, 2.2, 1.15, "Open land", 0),
    "Sir Bani Yas Island, UAE": (24.32, 52.60, 6.0, 2.3, 1.15, "Open land", 0), "Sweihan, UAE (inland)": (24.535, 55.289, 5.6, 2.2, 1.12, "Desert, very flat", 0),
    "Strong wind on land (teaching values)": (0.0, 0.0, 9.0, 2.0, 1.20, "Open land", 0), "Shallow sea (teaching values)": (0.0, 0.0, 9.0, 2.1, 1.22, "Sea", 30), "Deep sea (teaching values)": (0.0, 0.0, 9.5, 2.1, 1.22, "Sea", 120)}
USES = {"A wind farm for the grid": "grid", "A village, an island or a factory": "village", "One house or farm": "house"}
KINDS_R = {"three": "Horizontal axis, 3 blades", "two": "Horizontal axis, 2 blades", "darrieus": "Vertical axis, Darrieus", "savonius": "Vertical axis, Savonius"}
STEPS = ["1 Place and wind", "2 Which type?", "3 Your turbine", "4 Best design", "5 Download"]
DEFAULT = dict(lat=24.02, lon=51.76, speed=6.3, k=2.5, rho=1.15, setting="Open land", depth=30.0, v50=0.0, homes=1500, tip=0, use="A wind farm for the grid", why="",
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


step = st.segmented_control("Step", STEPS, default=STEPS[0], key="wt_step", label_visibility="collapsed") or STEPS[0]
GUIDE = {  # short version of Wind_Turbine_Designer_Tutorial.docx: what to do, what you must see (class example), a question
    0: ("Choose the example “Al Sila area, UAE (class example)”. For your own country, upload `sites.geojson` from the folder `wind`.", "6.3 m/s, k 2.5, 1.15 kg/m³. Power in the wind 227 W/m², class III.", "Most hours are near 6 m/s, but most of the energy comes between 8 and 11 m/s. Why?"),
    1: ("Keep “A wind farm for the grid”, homes at 1 500 m, no limit for the tip. Then try a village and one house, and read the reasons in the table.", "“Large rotor for low wind” is first with 69 USD/MWh. The medium turbine needs 72, the small rotor 84.", "The small rotor is the cheapest turbine to buy. Why is its electricity the most expensive here?"),
    2: ("Start with 4 500 kW, 260 W/m², hub 110 m, tip speed 82 m/s. Open the four tabs one after the other.", "Rotor 148 m, 11 510 MWh a year, capacity factor 0.29, 72 USD/MWh, largest push 586 kN at 9.8 m/s.", "After 9.8 m/s the push falls although the wind gets stronger. What do the blades do?"),
    3: ("Look at the map first, then click “Take the best design as my turbine” and go back to step 3.", "The star is at 180 W/m² and 120 m, 68.7 USD/MWh. Your first idea is 4.9 % more expensive. 31 of 155 designs are within 2 % of the best one.", "The valley is flat. Which second reason would you use to choose: transport, height, noise?"),
    4: ("Write two sentences about your choice, tick the box and download. Open step 4 before, otherwise two sheets are missing.", "A ZIP file with an Excel table, two pictures, the design as JSON and the sources.", "Which value did you not check? Write it down now: it belongs into your article.")}
if st.toggle("Show the tutorial", key="wt_guide", help="A short guide for each step, with the numbers of the class example. The full tutorial with pictures and three tasks is on the page of session 6."):
    g_ = GUIDE[STEPS.index(step)]
    st.info(f"**Do.** {g_[0]}\n\n**You must see** (class example). {g_[1]}\n\n**Think.** {g_[2]}")
st.markdown("---")

# ================================================================ step 1
if step == STEPS[0]:
    a, b = st.columns([1.1, 1.3], gap="large")
    with a:
        st.subheader("Your place")

        def example():
            la, lo, sp, k, rho, se, de = EXAMPLES[S["wt_example"]]
            put(lat=la, lon=lo, speed=sp, k=k, rho=rho, setting=se, depth=float(de or 30))
        st.selectbox("Start with an example", list(EXAMPLES), key="wt_example", on_change=example, help="The UAE values are read from the Global Wind Atlas 4 (100 m) and rounded.")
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

# ================================================================ step 5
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
    def pack(stamp, flat_js, table, lib):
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
            z.writestr("READ_ME.txt", f"{NOTE}\nSources: Global Wind Atlas 4 (wind of the UAE examples), NREL Cost of Wind Energy Review 2024 Edition, NREL/TP-500-40566, NREL turbine-models (BSD 3-Clause), IEC 61400-1.\nWrite every caption in your own words, and name the source of your prices.\n")
        return b.getvalue()
    data = pack(STAMP, json.dumps(flat, default=float), S.get("wt_table"), S.get("wt_lib"))
    st.download_button("Download my design (ZIP: Excel, pictures, JSON)", data, file_name="my_wind_turbine.zip", mime="application/zip", type="primary", icon="⬇️")
    if not S.get("wt_table"):
        st.info("Open step 4 once: then the best design for each wind speed and the published turbines are also in your files.")
st.caption(NOTE + " Best sites and turbines from this page are a start, not a decision.")
