import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import io, types, zipfile
from common import *
from release import *
import numpy as np
import plotly.graph_objects as go

SESSION = 8
setup()
st.markdown("<style>div[data-testid='stMetricValue'] {font-size: 1.45rem;}</style>", unsafe_allow_html=True)
st.title("Water turbine designer")
st.markdown("Kaplan, Francis or Pelton? Bring the flow of your river, compare the types, design the runner and the pipe, find the best size, and plan a pumped storage plant.")
if not is_open(SESSION):
    st.info(f"🔒 The water turbine designer opens with session {SESSION}. Your lecturer opens it during the course.")
    with st.expander("Lecturer: open it with your password"):
        with st.form("hy_login", border=False):
            w = st.text_input("Password", type="password")
            if st.form_submit_button("Open", type="primary"):
                time.sleep(1)
                if login(w):
                    st.rerun()
                st.error("Wrong password, or no password is set.")
    st.stop()


@st.cache_resource(show_spinner="Loading the calculation ...")
def load_engine(stamp, _files):
    e = types.ModuleType("hydro_engine")
    exec(compile(_files["hydro_engine.py"].decode(), "hydro_engine.py", "exec"), e.__dict__)
    e.LIB = json.loads(_files["hydro_library.json"])["turbines"]
    e.EXAMPLES = json.loads(_files["hydro_examples.json"])
    return e


files = bundle({"id": "s08_engine", "session": SESSION})
if files is None:
    st.error("The calculation cannot be opened. Please tell your lecturer.")
    st.stop()
STAMP = (CONTENT / "s08_engine.bin").stat().st_mtime
E = load_engine(STAMP, files)

BLUE = "#1D5C8F"
NOTE = "First design with simple models. Not validated. The flow of most examples is a model, the prices are a world average (IRENA, 2025)."
STEPS = ["1 Place and river", "2 Which type?", "3 Your turbine", "4 Best design", "5 Pumped storage", "6 Download"]
FIRST = list(E.EXAMPLES)[0]
F0 = E.EXAMPLES[FIRST]
DEFAULT = dict(lat=F0["lat"], lon=F0["lon"], mean=F0["mean"], head=F0["head"], pipe=F0["pipe"], eco=F0["eco"], sea=F0["sea"], why="", kind=F0["kind"], xq=1.0, units=2, dpipe=0.0, rpm=0, jets=0,
               price=80.0, rate=7.0, years=30, level=0.52, service=0.0, src="", s_mw=250.0, s_h=6.0, s_head=150.0, s_len=1200.0, s_eta=91.0, s_buy=20.0, s_days=330, s_lake=False, s_evap=2.0, s_depth=20.0, choice="", agree=False)
S = st.session_state
keep = S.setdefault("hy_keep", {})
for q_, v_ in DEFAULT.items():
    S["hy_" + q_] = S.get("hy_" + q_, keep.get(q_, v_))
    keep[q_] = S["hy_" + q_]
S.setdefault("hy_shape", F0["shape"]); S.setdefault("hy_shape_from", F0["from"])
V = {q_: S["hy_" + q_] for q_ in DEFAULT}
SHOW = lambda x, d=0: f"{x:,.{d}f}".replace(",", " ")


def num(label, key, lo, hi, step, help=None, where=st, fmt=None):
    return where.number_input(label, lo, hi, step=step, key="hy_" + key, help=help, format=fmt or (None if isinstance(step, int) else "%.2f" if step < 0.1 else "%.1f"))


def put(**k):
    for a, b in k.items():
        S["hy_" + a] = keep[a] = b


def curve_of(v):
    s = np.array(S["hy_shape"], float)
    return s / np.trapezoid(s, E.EX / 100) * v["mean"]


def place_of(v):
    return dict(curve=curve_of(v), head=v["head"], length=v["pipe"], eco=v["eco"], z=v["sea"])


def money(v):
    return dict(level=v["level"], rate=v["rate"] / 100, years=int(v["years"]), service=(v["service"] / 100) or None, price=v["price"])


def mine(**new):
    v = {**V, **new}
    return E.plant(place_of(v), v["kind"], v["xq"] * v["mean"], int(v["units"]), D_pipe=v["dpipe"] or None, rpm=v["rpm"] or None, jets=int(v["jets"]) or None, **money(v))


def png(draw, w=8, h=4.5):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False}):
        f, a = plt.subplots(figsize=(w, h)); draw(a, f); f.tight_layout()
        b = io.BytesIO(); f.savefig(b, dpi=300); plt.close(f)
    return b.getvalue()


step = st.segmented_control("Step", STEPS, default=STEPS[0], key="hy_step", label_visibility="collapsed") or STEPS[0]
if st.toggle("Show the tutorial", key="hy_guide", help="A short guide for each step, with the numbers of the class example. The full tutorial with pictures and tasks is on the page of session 8."):
    g_ = E.EXAMPLES[FIRST]["guide"][STEPS.index(step)]
    st.info(f"**Do.** {g_[0]}\n\n**You must see** (class example). {g_[1]}\n\n**Think.** {g_[2]}")
st.markdown("---")

# ================================================================ step 1
if step == STEPS[0]:
    a, b = st.columns([1.1, 1.3], gap="large")
    with a:
        st.subheader("Your place")

        def example():
            x = E.EXAMPLES[S["hy_example"]]
            put(lat=x["lat"], lon=x["lon"], mean=x["mean"], head=x["head"], pipe=x["pipe"], eco=x["eco"], sea=x["sea"], kind=x["kind"], xq=1.0, units=2, dpipe=0.0, rpm=0, jets=0)
            S["hy_shape"], S["hy_shape_from"] = x["shape"], x["from"]
        st.selectbox("Start with an example", list(E.EXAMPLES), key="hy_example", on_change=example)
        up = st.file_uploader("Or your own files: `sites.geojson` from the folder `hydro` (notebook 06), `water_turbine_year.csv` (notebook 07)", type=["geojson", "json", "csv"], accept_multiple_files=True)
        for f_ in up or []:
            try:
                if f_.name.lower().endswith(".csv"):
                    t = pd.read_csv(f_); s_ = np.interp(E.EX, t["percent_of_days"], t["flow_m3_s"])
                    if not (s_.sum() > 0 and (s_ >= 0).all()): raise ValueError
                    st.button("Use this flow curve", key="hy_c" + f_.name, type="primary", on_click=lambda s_=s_, n_=f_.name: (S.__setitem__("hy_shape", [float(x) for x in s_]), S.__setitem__("hy_shape_from", "your file " + n_), put(mean=round(float(np.trapezoid(s_, E.EX / 100)), 2))))
                else:
                    names = {f"place {x['properties']['rank']}: {x['properties']['flow_m3_s']} m³/s, {x['properties']['fall_m']} m": x for x in json.load(f_)["features"]}
                    pick = st.radio("Your places", list(names))

                    def take():
                        x = names[pick]; q = x["properties"]
                        put(lon=float(x["geometry"]["coordinates"][0]), lat=float(x["geometry"]["coordinates"][1]), mean=float(q["flow_m3_s"]), head=float(q["fall_m"]), pipe=round(float(q["length_km"]) * 700, -1), eco=round(0.1 * float(q["flow_m3_s"]), 3), dpipe=0.0, rpm=0, jets=0)
                    st.button("Use this place", on_click=take, type="primary")
            except Exception:
                st.error(f"{f_.name}: this is not a file of notebook 06 or 07.")
        c, d = st.columns(2)
        num("Latitude, north", "lat", -60.0, 75.0, 0.01, where=c); num("Longitude, east", "lon", -180.0, 180.0, 0.01, where=d)
        num("Mean flow, m³/s", "mean", 0.05, 5000.0, 0.1, where=c, fmt="%.2f"); num("Height difference, m", "head", 1.5, 1500.0, 1.0, where=d)
        num("Length of the pipe, m", "pipe", 0.0, 20000.0, 50.0, where=c, help="0 for a power house at the dam"); num("Stays in the river, m³/s", "eco", 0.0, 1000.0, 0.05, where=d, help="Every country has a rule. Greece: the largest of 30 % of the mean of June to August, 50 % of the mean of September, or 0.03 m³/s")
        num("Height above the sea, m", "sea", 0.0, 4000.0, 50.0, where=c, help="For cavitation: high places have less air pressure")

        @st.cache_data(show_spinner="Asking the river model ...", max_entries=50, ttl=86400)
        def glofas(lat, lon, mean):
            import requests

            def ask(pts, a, b):
                r = requests.get("https://flood-api.open-meteo.com/v1/flood", params=dict(latitude=",".join(f"{x:.4f}" for x, _ in pts), longitude=",".join(f"{y:.4f}" for _, y in pts), daily="river_discharge", start_date=a, end_date=b, cell_selection="nearest"), timeout=60)
                r.raise_for_status(); js = r.json()
                return [(np.array([x for x in q["daily"]["river_discharge"] if x is not None], float), q["latitude"], q["longitude"]) for q in (js if isinstance(js, list) else [js])]
            near = [(abs(math.log(s.mean() / mean)), la, lo) for s, la, lo in ask([(lat + i * .05, lon + j * .05) for i in (0, -1, 1) for j in (0, -1, 1)], "2015-01-01", "2015-12-31") if len(s) and s.mean() > 0]
            if not near: return None
            s, la, lo = ask([min(near)[1:]], "2008-01-01", "2022-07-31")[0]
            return ([float(x) for x in E.fdc(s)], la, lo, float(s.mean())) if len(s) > 700 and s.mean() > 0 else None

        if st.button("Get the flow of the year for this point (GloFAS model)", help="Open-Meteo, daily values 2008 to 2022. The nearest model cell with a similar mean flow is taken, and scaled to your mean flow"):
            try:
                g = glofas(V["lat"], V["lon"], V["mean"])
                if g is None: st.warning("The model has no river here. Take a point on a larger river, or keep the present curve.")
                else:
                    S["hy_shape"], S["hy_shape_from"] = g[0], f"GloFAS v4 cell {g[1]:.3f}, {g[2]:.3f} (model mean {g[3]:.2f} m³/s, scaled)"; st.rerun()
            except Exception:
                st.error("The river flow service did not answer. Try again later, or use the file of notebook 07.")
        st.text_area("Why this place?", key="hy_why", height=70)
    with b:
        st.subheader("Its river")
        C = curve_of(V)
        fig = go.Figure(go.Scatter(x=E.EX, y=C, line=dict(color=BLUE, width=3), name="flow"))
        fig.add_hline(y=V["mean"], line=dict(color=GREY, dash="dot"), annotation_text="mean"); fig.add_hline(y=V["eco"], line=dict(color="#6A994E", dash="dash"), annotation_text="stays in the river", annotation_position="bottom right")
        fig.update_xaxes(title="% of the days with at least this flow"); fig.update_yaxes(title="flow, m³/s", range=[0, float(np.interp(2, E.EX, C)) * 1.05]); chart(fig, 380)
        st.caption("Flow curve: " + S["hy_shape_from"])
        c = st.columns(3); c[0].metric("On 30 % of the days", f"{np.interp(30, E.EX, C):.2f} m³/s"); c[1].metric("On half of the days", f"{np.interp(50, E.EX, C):.2f} m³/s"); c[2].metric("On 95 % of the days", f"{np.interp(95, E.EX, C):.2f} m³/s")
        th = E.power_kW(V["mean"], V["head"])
        box(f"All the water on the whole height would give {SHOW(th / 1000, 2)} MW as a mean, {SHOW(th * 8.76 / 1000, 1)} GWh a year. A real plant gets a part of it.")
        box("The flow is a model, not a measurement. In dry countries the error can be larger than the flow itself. A real project measures the river for years.", "warn")

# ================================================================ step 2
elif step == STEPS[1]:
    st.subheader("Which type of turbine fits?")
    a, b = st.columns(2)
    num("Design flow / mean flow", "xq", 0.1, 4.0, 0.1, where=a, help="1.0: the plant can use the mean flow. Larger: it also uses the wet months, but stands idle longer")
    num("Number of machines", "units", 1, 8, 1, where=b)
    V = {q_: S["hy_" + q_] for q_ in DEFAULT}
    L = E.finder(place_of(V), V["xq"] * V["mean"], int(V["units"]), **money(V)); good = [o for o in L if o["ok"]]
    if good:
        g = good[0]; r = g["r"]
        st.success(f"**{g['name']}** has the lowest cost of the possible types: {r['lcoe']:.0f} USD/MWh, {r['P'] / 1000:.2f} MW, runner {r['size']['D']:.2f} m, {r['size']['rpm']:.0f} turns a minute.")
    else:
        st.warning("No type fits. Read the reasons: more machines, another pipe or another place can help.")
    st.dataframe([{"": "✅" if o["ok"] else "❌", "Type": o["name"], "Why not, or for what": o["why"] or o["line"], "MW": round(o["r"]["P"] / 1000, 2), "GWh a year": round(o["r"]["net"] / 1000, 1), "Capacity factor": round(o["r"]["cf"], 2), "Runner, m": round(o["r"]["size"]["D"], 2), "Turns a minute": round(o["r"]["size"]["rpm"]), "USD/MWh": round(o["r"]["lcoe"])} for o in L],
                 hide_index=True, width="stretch", height=250, column_config={"": st.column_config.TextColumn(width=30), "Why not, or for what": st.column_config.TextColumn(width=330)})
    if good:
        S.setdefault("hy_pick", good[0]["kind"])
        if S["hy_pick"] not in [o["kind"] for o in good]: S["hy_pick"] = good[0]["kind"]
        c = st.columns([2, 1]); c[0].selectbox("Take one of the possible types", [o["kind"] for o in good], format_func=lambda k: E.TYPES[k]["name"], key="hy_pick")
        c[1].markdown("<div style='height:28px'></div>", unsafe_allow_html=True); c[1].button("Use it in step 3", type="primary", on_click=lambda: put(kind=S["hy_pick"], rpm=0, jets=0))
    a, b = st.columns(2, gap="large")
    with a:
        st.markdown("#### Efficiency when the river is low")
        Hn = L[0]["r"]["Hn"]; x = np.linspace(0.02, 1, 120); fig = go.Figure()
        for k, col, h_ in (("pelton", "#A8442F", 300), ("francis", TEAL, 100), ("kaplan", ORANGE, 12), ("propeller", "#8A7B5A", 12), ("crossflow", "#8E6BBF", 40)):
            fig.add_scatter(x=100 * x, y=100 * E.efficiency(k, 5 * x, 5.0, h_, 4), name=E.TYPES[k]["name"], line=dict(color=col, width=3))
        fig.update_xaxes(title="flow, % of the design flow"); fig.update_yaxes(title="efficiency, %", range=[0, 100]); chart(fig, 380)
        st.caption("Each type at a typical head. Formulas: RETScreen, small hydro chapter.")
    with b:
        st.markdown("#### Real turbines and your place")
        fig = go.Figure()
        for k, col in (("pelton", "#A8442F"), ("francis", TEAL), ("kaplan", ORANGE)):
            t = [q for q in E.LIB if q["kind"] == k]; Q_ = [q["Q"] or q["P"] * 1e6 / (9810 * q["H"] * .91) for q in t]
            fig.add_scatter(x=Q_, y=[q["H"] for q in t], mode="markers", name=E.TYPES[k]["name"], marker=dict(color=col, size=10), text=[q["name"] for q in t])
        fig.add_scatter(x=[V["xq"] * V["mean"] / V["units"]], y=[V["head"]], mode="markers", name="your place", marker=dict(symbol="star", size=20, color=BLUE))
        fig.update_xaxes(type="log", title="flow of one machine, m³/s"); fig.update_yaxes(type="log", title="head, m"); chart(fig, 380)
        st.caption("Data of the makers ANDRITZ and Voith. The flow is calculated from power and head where it is not published.")

# ================================================================ step 3
elif step == STEPS[2]:
    a, b = st.columns([1, 2.1], gap="large")
    with a:
        st.subheader("Your turbine")
        st.selectbox("Type", list(E.TYPES), format_func=lambda k: E.TYPES[k]["name"], key="hy_kind")
        num("Design flow / mean flow", "xq", 0.1, 4.0, 0.1); num("Number of machines", "units", 1, 8, 1)
        num("Diameter of the pipe, m (0 = usual)", "dpipe", 0.0, 15.0, 0.1, help="Usual: at most 4 m/s and at most 5 % of the head is lost")
        num("Turns a minute (0 = usual)", "rpm", 0, 1500, 25, help="A generator without gearbox can only have 3000 / pole pairs at 50 Hz: 1500, 1000, 750, 600, 500, 428.6, 375 ...")
        if S["hy_kind"] in ("pelton", "turgo"): num("Jets (0 = usual)", "jets", 0, 6, 1)
        with st.expander("Money"):
            num("What one MWh brings, USD", "price", 5.0, 500.0, 5.0); num("Interest, %", "rate", 0.0, 20.0, 0.5); num("Life, years", "years", 10, 80, 1)
            num("Price level (0.52 = world, 1 = USA)", "level", 0.2, 2.0, 0.02, help="1: model of the Oak Ridge National Laboratory, USA, USD of 2014. 0.52: brings it to the world average of IRENA for 2025")
            num("Yearly service, % of the investment (0 = usual)", "service", 0.0, 10.0, 0.5, help="IRENA: 3 % for small and 2 % for large plants"); st.text_input("Where do your prices come from?", key="hy_src")
    V = {q_: S["hy_" + q_] for q_ in DEFAULT}; r = mine()
    with b:
        if r is None:
            st.error("The pipe takes most of the head. Take a larger pipe or less water."); st.stop()
        s, t = r["size"], E.TYPES[r["kind"]]; fo = E.forces(r)
        o = next(q for q in E.finder(place_of(V), V["xq"] * V["mean"], int(V["units"]), **money(V)) if q["kind"] == r["kind"])
        if not o["ok"]: st.warning("This type does not fit well here: " + o["why"] + ".")
        c = st.columns(4); c[0].metric("Power", f"{r['P'] / 1000:.2f} MW"); c[1].metric("Energy, GWh/year", f"{r['net'] / 1000:.1f}"); c[2].metric("Capacity factor", f"{r['cf']:.2f}"); c[3].metric("Cost, USD/MWh", f"{r['lcoe']:.0f}")
        c = st.columns(4); c[0].metric("Runner", f"{s['D']:.2f} m"); c[1].metric("Turns a minute", f"{s['rpm']:.0f}"); c[2].metric("Net head", f"{r['Hn']:.0f} m"); c[3].metric("Water used", f"{100 * r['water']:.0f} %")
        t1, t2, t3, t4, t5 = st.tabs(["The year", "Runner", "Pipe", "Forces and place", "Cost"])
        with t1:
            fig = go.Figure(go.Scatter(x=E.EX, y=r["curve_P"] / 1000, fill="tozeroy", line=dict(color=BLUE, width=3))); fig.update_xaxes(title="% of the year"); fig.update_yaxes(title="power, MW"); chart(fig, 300)
            fig = go.Figure(); C = curve_of(V); fig.add_scatter(x=E.EX, y=C, name="river", line=dict(color=GREY, dash="dot")); fig.add_scatter(x=E.EX, y=np.where(r["eff"] > 0, r["use"], 0), name="through the turbines", line=dict(color=TEAL, width=3))
            fig.update_xaxes(title="% of the year"); fig.update_yaxes(title="m³/s", range=[0, float(np.interp(2, E.EX, C))]); chart(fig, 280)
            st.caption(f"Full power on {100 * float((r['curve_P'] > .98 * r['P']).mean()):.0f} % of the days, no power on {100 * float((r['curve_P'] <= 0).mean()):.0f} %. 4 % of the time for repair and 5 % losses of generator and transformer are inside.")
        with t2:
            tr = E.triangles(r)
            rows = [("Specific speed nQE", f"{s['nqe']:.3f}"), ("Poles of the generator", s["poles"]), ("Speed of the rim", f"{s['u']:.1f} m/s")]
            if r["kind"] in ("pelton", "turgo"):
                rows += [("Jets", s["jets"]), ("Diameter of one jet", f"{1000 * s['jet']:.0f} mm"), ("Speed of the jet", f"{s['c1']:.1f} m/s"), ("Wheel / jet", f"{s['ratio']:.1f} (at least about 8)"), ("Buckets", s["buckets"]), ("Width of a bucket", f"{1000 * s['width']:.0f} mm")]
                fig = go.Figure(go.Scatter(x=tr["x"], y=100 * tr["eta"], line=dict(color=BLUE, width=3))); fig.add_vline(x=tr["x0"], line=dict(color=ORANGE, dash="dash"), annotation_text="yours"); fig.update_xaxes(title="speed of the wheel / speed of the jet"); fig.update_yaxes(title="efficiency of the wheel, %"); chart(fig, 300)
                st.caption("The best wheel moves with almost half of the speed of the water. Then the water falls down with little speed: it has given its energy away.")
            elif r["kind"] == "francis":
                rows += [("Outlet diameter", f"{s['D']:.2f} m"), ("Inlet diameter", f"{s['D1']:.2f} m"), ("Height of the inlet", f"{tr['b1']:.2f} m"), ("Angle of the guide vanes", f"{tr['guide']:.0f}°"), ("Blade angle at the inlet", f"{tr['beta1']:.0f}°"), ("Blade angle at the outlet, rim", f"{tr['beta3']:.0f}°"), ("Speed energy behind the runner", f"{100 * tr['exit_loss']:.0f} % of the head")]
                u1, cu, cm = tr["u1"], tr["cu1"], tr["cm"]; fig = go.Figure()
                for x_, y_, n_, col in (([0, u1], [0, 0], "u: runner", GREY), ([0, cu], [0, cm], "c: water", BLUE), ([u1, cu], [0, cm], "w: water seen from the runner", ORANGE)): fig.add_scatter(x=x_, y=y_, name=n_, mode="lines+markers", line=dict(color=col, width=4))
                fig.update_xaxes(title="m/s"); fig.update_yaxes(title="m/s", scaleanchor="x"); chart(fig, 300); st.caption("Speeds at the inlet of the runner. Euler: head x g x efficiency = u x (part of c along u).")
            elif r["kind"] in ("kaplan", "propeller"):
                rows += [("Outer diameter", f"{s['D']:.2f} m"), ("Hub", f"{s['Di']:.2f} m"), ("Speed of the water through the runner", f"{tr['ca']:.1f} m/s"), ("Speed energy behind the runner", f"{100 * tr['exit_loss']:.0f} % of the head")]
                fig = go.Figure(); fig.add_scatter(x=tr["r"], y=tr["beta1"], name="blade angle at the inlet", line=dict(color=BLUE, width=3)); fig.add_scatter(x=tr["r"], y=tr["beta2"], name="at the outlet", line=dict(color=ORANGE, width=3)); fig.update_xaxes(title="distance from the axis, m"); fig.update_yaxes(title="degrees"); chart(fig, 300)
                st.caption("The blade is twisted: steep at the hub, flat at the rim, like the blade of a wind turbine. The draft tube below must win back most of the speed energy.")
            else:
                rows += [("Width of the runner", f"{s['width']:.2f} m"), ("Speed of the water", f"{s['c1']:.1f} m/s")]
            st.dataframe([{"Value": a_, "Result": str(b_)} for a_, b_ in rows], hide_index=True, width="stretch")
            near = sorted([q for q in E.LIB if q["kind"] == ("kaplan" if r["kind"] == "propeller" else r["kind"])], key=lambda q: abs(math.log(q["H"] / r["Hn"])) + .5 * abs(math.log(q["P"] * 1000 / (r["P"] / r["units"]))))[:3]
            if near: st.markdown("**Real turbines that are most like yours**"); st.dataframe([{"Plant": q["name"], "MW": q["P"], "Head, m": q["H"], "Turns a minute": q["rpm"] or "not published", "Runner, m": q["D"], "Source": q["source"]} for q in near], hide_index=True, width="stretch", column_config={"Source": st.column_config.LinkColumn(display_text="open")})
        with t3:
            if not r["pipe"]: st.info("No pipe: the power house stands at the dam.")
            else:
                pi_ = r["pipe"]; Du = E.usual_pipe(r["Qd"], V["pipe"], V["head"]); Ds = np.linspace(0.6 * Du, 1.7 * Du, 23); g_ = []
                for D_ in Ds:
                    q = mine(dpipe=float(D_)); g_.append(np.nan if q is None else q["gain"] / 1000)
                fig = go.Figure(go.Scatter(x=Ds, y=g_, line=dict(color=BLUE, width=3))); fig.add_vline(x=pi_["D"], line=dict(color=ORANGE, dash="dash"), annotation_text="yours"); fig.update_xaxes(title="diameter of the pipe, m"); fig.update_yaxes(title="gain, thousand USD a year"); chart(fig, 300)
                st.caption("A thin pipe is cheap but eats head. A thick pipe is heavy. Steel: 4 USD/kg in place, a teaching value.")
                st.dataframe([{"Value": a_, "Result": b_} for a_, b_ in (("Diameter", f"{pi_['D']:.2f} m"), ("Speed of the water", f"{pi_['v']:.1f} m/s"), ("Loss of head", f"{pi_['loss']:.1f} m, {100 * pi_['loss'] / V['head']:.1f} %"), ("Extra pressure when the valve closes in 8 s", f"{pi_['surge']:.0f} m"), ("Extra pressure when it closes at once", f"{pi_['surge_fast']:.0f} m"), ("Wall of steel", f"{pi_['wall']:.0f} mm"), ("Steel", f"{pi_['tonnes']:.0f} t"))], hide_index=True, width="stretch")
                box("Never close a long pipe quickly. The moving water pushes like a train: this water hammer can break the pipe.", "warn")
        with t4:
            rows = [("Torque on the shaft", f"{fo['torque']:.1f} kNm"), ("Shaft, about", f"{fo['shaft']:.2f} m"), ("Speed when the grid fails (runaway)", f"up to {fo['runaway']:.0f} turns a minute")]
            if "jet_force" in fo: rows.append(("Force of one jet", f"{fo['jet_force']:.1f} kN"))
            if "axial" in fo: rows.append(("Water pushes down on the runner", f"{fo['axial']:.0f} kN"))
            st.dataframe([{"Value": a_, "Result": b_} for a_, b_ in rows], hide_index=True, width="stretch")
            if r["hs"] is not None:
                (st.success if r["hs"] > 0 else st.warning)(f"Cavitation: the runner must stand at most **{abs(r['hs']):.1f} m {'above' if r['hs'] > 0 else 'UNDER'}** the water below the plant." + ("" if r["hs"] > 0 else " The power house must be dug into the ground. A slower turbine helps."))
                fig = go.Figure(); L_ = []
                for pp in range(2, 31):
                    q = mine(rpm=3000 / pp)
                    if q and q["hs"] is not None and 0.4 * s["rpm"] <= 3000 / pp <= 2.2 * s["rpm"]: L_.append((3000 / pp, q["hs"], q["size"]["D"]))
                if L_:
                    fig.add_scatter(x=[q[0] for q in L_], y=[q[1] for q in L_], mode="lines+markers", name="highest place of the runner, m", line=dict(color=BLUE, width=3)); fig.add_scatter(x=[q[0] for q in L_], y=[q[2] for q in L_], mode="lines+markers", name="runner diameter, m", line=dict(color=ORANGE, width=3)); fig.add_hline(y=0, line=dict(color=GREY)); fig.update_xaxes(title="turns a minute"); fig.update_yaxes(title="m"); chart(fig, 300)
                    st.caption("A fast machine is small and cheap, but it must sit deep. A slow machine is large and can stand higher.")
            else: st.info("Impulse turbines work in air: no cavitation problem of this kind. They must stay above the highest water below the plant.")
        with t5:
            st.markdown(f"Investment **{r['capex'] / 1e6:.1f} million USD**, {SHOW(r['capex_kW'])} USD/kW. Yearly gain at {V['price']:.0f} USD/MWh: **{r['gain'] / 1e6:+.2f} million USD**.")
            m_ = V["level"] / 0.52 * r["units"] * E.machine_usd(r["kind"], r["P"] / r["units"], r["Hn"])
            fig = go.Figure(go.Bar(y=["dam, pipe, building, planning", "turbines and generators"], x=[(r["capex"] - m_) / r["P"], m_ / r["P"]], orientation="h", marker_color=[TEAL, ORANGE])); fig.update_xaxes(title="USD/kW"); chart(fig, 200)
            st.caption("Whole plant: O'Connor and others, ORNL/TM-2015/471, brought to the world average of IRENA (2025: 2 079 USD/kW, small plants 2 547). Machines: Ogayar and Vidal (2009), made for less than 2 MW, so for larger ones it is only a rough guide. Use prices of your country in an article.")

# ================================================================ step 4
elif step == STEPS[3]:
    st.subheader("How large should the plant be?")
    P_ = place_of(V); M_ = money(V); X = np.round(np.arange(0.2, 3.01, 0.1), 2)

    @st.cache_data(show_spinner="Calculating all sizes ...", max_entries=60)
    def sizes(stamp, js, kind, M):
        d = json.loads(js); d["curve"] = np.array(d["curve"])
        return {u: E.best_flow(d, kind, u, X, **dict(M)) for u in (1, 2, 3, 4)}
    A = sizes(STAMP, json.dumps({k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in P_.items()}), V["kind"], tuple(M_.items())); flat = [(u, q) for u, v in A.items() for q in v]
    ch = min(flat, key=lambda t: t[1]["lcoe"]); ri = max(flat, key=lambda t: t[1]["gain"]); me = mine()
    c = st.columns(3)
    c[0].metric("Cheapest MWh", f"{ch[1]['lcoe']:.0f} USD/MWh", f"{ch[1]['P'] / 1000:.2f} MW, {ch[0]} machine{'s' if ch[0] > 1 else ''}", delta_color="off"); c[1].metric("Largest gain", f"{ri[1]['gain'] / 1e6:.2f} M USD/year", f"{ri[1]['P'] / 1000:.2f} MW, {ri[0]} machine{'s' if ri[0] > 1 else ''}", delta_color="off")
    if me: c[2].metric("Your plant", f"{me['lcoe']:.0f} USD/MWh", f"{me['P'] / 1000:.2f} MW, gain {me['gain'] / 1e6:.2f} M USD/year", delta_color="off")
    a, b = st.columns(2, gap="large"); cols = {1: "#8A7B5A", 2: BLUE, 3: ORANGE, 4: "#8E6BBF"}
    for w_, key, ti, f_ in ((a, "lcoe", "USD/MWh", 1), (b, "gain", "gain, million USD a year", 1e-6)):
        with w_:
            fig = go.Figure()
            for u, v in A.items(): fig.add_scatter(x=[q["x"] for q in v], y=[q[key] * f_ for q in v], name=f"{u} machine{'s' if u > 1 else ''}", line=dict(color=cols[u], width=3))
            fig.add_vline(x=V["xq"], line=dict(color=GREY, dash="dash"), annotation_text="yours"); fig.update_xaxes(title="design flow / mean flow"); fig.update_yaxes(title=ti); chart(fig, 380)
    box("Two questions, two answers. The cheapest MWh comes from a small plant that runs all year. The largest gain comes from a larger plant that also uses the wet months. Say in your article which question you ask.")
    if ri[1]["gain"] <= 0: st.warning(f"At {V['price']:.0f} USD/MWh no size earns money here. Change the price in step 3, or look for a better place.")
    near = [q for u, q in flat if q["gain"] > 0.95 * ri[1]["gain"]] if ri[1]["gain"] > 0 else []
    if near: st.markdown(f"**{len(near)} designs** give at least 95 % of the largest gain: design flows from {min(q['x'] for q in near):.1f} to {max(q['x'] for q in near):.1f} times the mean flow.")
    c = st.columns(2); c[0].button("Take the largest gain as my plant", type="primary", on_click=lambda: put(xq=float(ri[1]["x"]), units=int(ri[0]), dpipe=0.0, rpm=0, jets=0)); c[1].button("Take the cheapest MWh", on_click=lambda: put(xq=float(ch[1]["x"]), units=int(ch[0]), dpipe=0.0, rpm=0, jets=0))
    S["hy_table"] = [{"Machines": u, "Design flow / mean": q["x"], "MW": round(q["P"] / 1000, 3), "GWh a year": round(q["net"] / 1000, 2), "Capacity factor": round(q["cf"], 3), "USD/MWh": round(q["lcoe"], 1), "Gain, USD a year": round(q["gain"]), "Water used": round(q["water"], 3)} for u, q in flat]
    st.markdown("---"); st.subheader("What matters most?")
    T = []
    for n_, k_ in (("20 % less water", dict(mean=0.8 * V["mean"], xq=V["xq"] / 0.8)), ("20 % more water", dict(mean=1.2 * V["mean"], xq=V["xq"] / 1.2)), ("two times more water stays in the river", dict(eco=2 * V["eco"])), ("10 % less height", dict(head=0.9 * V["head"])), ("interest 2 points higher", dict(rate=V["rate"] + 2)), ("prices 30 % higher", dict(level=1.3 * V["level"]))):
        q = mine(**k_)
        if q and me: T.append((n_, 100 * (q["lcoe"] / me["lcoe"] - 1)))
    T.sort(key=lambda t: abs(t[1])); fig = go.Figure(go.Bar(y=[t[0] for t in T], x=[t[1] for t in T], orientation="h", marker_color=[ORANGE if t[1] > 0 else TEAL for t in T], text=[f"{t[1]:+.0f} %" for t in T])); fig.update_xaxes(title="change of the cost of your plant, %"); chart(fig, 320); S["hy_sens"] = T
    st.caption("The plant is sized again for each case. Less height makes a smaller and cheaper plant, so the cost of one MWh changes little, but the energy falls.")

# ================================================================ step 5
elif step == STEPS[4]:
    st.subheader("Pumped storage: a battery of water")
    a, b = st.columns([1, 2.1], gap="large")
    with a:
        num("Power, MW", "s_mw", 1.0, 3000.0, 10.0); num("Hours at full power", "s_h", 1.0, 48.0, 0.5); num("Height between the lakes, m", "s_head", 50.0, 1200.0, 10.0); num("Length of the tunnel, m", "s_len", 100.0, 30000.0, 100.0)
        num("Efficiency of pump and of turbine, %", "s_eta", 75.0, 94.0, 0.5); num("Price of electricity for the pump, USD/MWh", "s_buy", 0.0, 200.0, 1.0); num("Days in use each year", "s_days", 50, 365, 5)
        st.checkbox("Both lakes exist already", key="hy_s_lake"); num("Evaporation, m of water a year", "s_evap", 0.0, 5.0, 0.1, help="Look for the value of your place"); num("Usable depth of the lake, m", "s_depth", 5.0, 80.0, 1.0)
    V = {q_: S["hy_" + q_] for q_ in DEFAULT}
    sto = lambda **k: E.storage(**{**dict(P_kW=V["s_mw"] * 1000, hours=V["s_h"], H=V["s_head"], L=V["s_len"], eta_t=V["s_eta"] / 100, eta_p=V["s_eta"] / 100, cycles=V["s_days"], buy=V["s_buy"], level=V["level"], lakes_exist=V["s_lake"], rate=V["rate"] / 100, years=40, evap_m=V["s_evap"], depth=V["s_depth"]), **k})
    q = sto()
    with b:
        c = st.columns(4); c[0].metric("Energy, MWh", SHOW(q["E"])); c[1].metric("Water", f"{q['V'] / 1e6:.2f} M m³"); c[2].metric("Comes back", f"{100 * q['round_trip']:.0f} %"); c[3].metric("USD/MWh back", f"{q['lcos']:.0f}")
        c = st.columns(4); c[0].metric("Flow", f"{q['Q']:.0f} m³/s"); c[1].metric("Tunnel", f"{q['D']:.1f} m"); c[2].metric("Lake", f"{q['area'] / 1e6:.2f} km²"); c[3].metric("Invest, USD/kW", SHOW(q["capex_kW"]))
        hh = np.arange(1, 25); fig = go.Figure(go.Scatter(x=hh, y=[sto(hours=float(h))["lcos"] for h in hh], line=dict(color=BLUE, width=3), mode="lines+markers")); fig.add_vline(x=V["s_h"], line=dict(color=ORANGE, dash="dash"), annotation_text="yours"); fig.update_xaxes(title="hours at full power, on each day of use"); fig.update_yaxes(title="USD for each MWh back"); chart(fig, 300)
        hh = np.arange(60, 801, 20); fig = go.Figure(go.Scatter(x=hh, y=[sto(H=float(h))["V"] / 1e6 for h in hh], line=dict(color=TEAL, width=3))); fig.add_vline(x=V["s_head"], line=dict(color=ORANGE, dash="dash"), annotation_text="yours"); fig.update_xaxes(title="height between the lakes, m"); fig.update_yaxes(title="million m³ of water"); chart(fig, 260)
        st.markdown(f"Of each MWh back, {q['fixed']:.0f} USD pay for the plant and {q['energy']:.0f} USD for the electricity of the pump. The sun takes **{q['evap'] / 1e6:.2f} million m³** from the upper lake each year, {100 * q['evap_share']:.0f} % of its water.")
        box("Check with Hatta, Dubai: 250 MW, 1 500 MWh, about 150 m, tunnel 1.2 km. Published: upper lake 5.3 million m³, 78.9 % comes back, 1.421 billion AED, about 1 550 USD/kW. Our simple model gives 4.2 million m³, 78 % and about 2 090 USD/kW.")
        st.caption("Cost: ORNL/TM-2015/471 for 40 to 1 150 MW, two new lakes or existing ones, same price level as in step 3. The model does not know the height: a high plant is cheaper in reality. Life 40 years, service 2 % a year: teaching values.")
    S["hy_storage"] = {k: float(v) for k, v in q.items()}

# ================================================================ step 6
else:
    st.subheader("Download your design"); r = mine()
    if r is None: st.error("Your plant in step 3 has no result. Go back and change the pipe."); st.stop()
    st.text_area("Which turbine and which size do you choose, and why? (it goes into your files)", key="hy_choice", height=90)
    st.checkbox("I have read that this is a first design with simple models, and I will say so in my article.", key="hy_agree")
    if not S["hy_agree"]: st.stop()
    if len(S["hy_choice"].strip()) < 30: st.info("Write two sentences about your choice first."); st.stop()
    s, p_ = r["size"], r["pipe"]
    flat = {"Latitude": V["lat"], "Longitude": V["lon"], "Mean flow, m3/s": V["mean"], "Flow curve": S["hy_shape_from"], "Height difference, m": V["head"], "Length of the pipe, m": V["pipe"], "Stays in the river, m3/s": V["eco"], "Type": E.TYPES[r["kind"]]["name"], "Machines": r["units"], "Design flow, m3/s": round(r["Qd"], 3), "Net head, m": round(r["Hn"], 1),
            "Power, kW": round(r["P"]), "Net energy, MWh/year": round(r["net"]), "Capacity factor": round(r["cf"], 3), "Share of the water used": round(r["water"], 3), "Runner diameter, m": round(s["D"], 3), "Turns a minute": round(s["rpm"], 1), "Specific speed nQE": round(s["nqe"], 4), "Jets": s.get("jets", "no jets"),
            "Highest place of the runner above the lower water, m": "not needed" if r["hs"] is None else round(r["hs"], 1), "Pipe diameter, m": round(p_["D"], 2) if p_ else "no pipe", "Loss of head, m": round(p_["loss"], 1) if p_ else 0, "Investment, USD": round(r["capex"]), "Investment, USD/kW": round(r["capex_kW"]), "Interest, %": V["rate"], "Life, years": V["years"],
            "Cost of electricity, USD/MWh": round(r["lcoe"], 1), "Price for the gain, USD/MWh": V["price"], "Gain, USD a year": round(r["gain"]), "Why this place": V["why"], "Choice": S["hy_choice"], "Source of prices": V["src"] or "values of the app (ORNL 2015 at the level of IRENA 2025)", "Note": NOTE, "Made with": "MEC 526 Water turbine designer, Dr. Muhammad Saeed, saeed.aarib@gmail.com"}
    st.dataframe([{"Value": k, "Result": str(v)} for k, v in flat.items()], hide_index=True, width="stretch", height=420)

    @st.cache_data(show_spinner="Making your files ...", max_entries=20)
    def pack(stamp, flat_js, table, storage):
        flat = json.loads(flat_js); b = io.BytesIO(); x = io.BytesIO()
        with pd.ExcelWriter(x, engine="openpyxl") as w:
            pd.DataFrame([{"Value": k, "Result": v} for k, v in flat.items()]).to_excel(w, sheet_name="Design", index=False)
            pd.DataFrame({"% of the days": E.EX, "River, m3/s": curve_of(V), "Through the turbines, m3/s": np.where(r["eff"] > 0, r["use"], 0), "Efficiency": r["eff"], "Power, kW": r["curve_P"]}).to_excel(w, sheet_name="Year", index=False)
            if table: pd.DataFrame(table).to_excel(w, sheet_name="All sizes", index=False)
            if storage: pd.DataFrame([{"Value": k, "Result": v} for k, v in storage.items()]).to_excel(w, sheet_name="Pumped storage", index=False)
            pd.DataFrame(E.LIB).rename(columns={"P": "MW", "H": "head, m", "D": "runner, m", "Q": "flow, m3/s"}).to_excel(w, sheet_name="Real turbines", index=False)
            for ws in w.book.worksheets:
                for col in ws.columns: ws.column_dimensions[col[0].column_letter].width = min(60, max(len(str(c.value or "")) for c in col) + 2)
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("water_turbine_design.xlsx", x.getvalue()); z.writestr("water_turbine_design_app.json", json.dumps(flat, indent=1, ensure_ascii=False))

            def d1(a, f):
                a.plot(E.EX, curve_of(V), color=GREY, ls=":", lw=2, label="river"); a.plot(E.EX, np.where(r["eff"] > 0, r["use"], 0), color=TEAL, lw=2, label="through the turbines"); a.set(xlabel="Share of the days, %", ylabel="Flow, m³/s", ylim=(0, float(np.interp(2, E.EX, curve_of(V))))); a.legend(frameon=False)
            z.writestr("figure_flow_curve.png", png(d1)); z.writestr("figure_power_year.png", png(lambda a, f: (a.fill_between(E.EX, r["curve_P"] / 1000, color=BLUE, alpha=.75), a.set(xlabel="Share of the year, %", ylabel="Power, MW"))))
            if table:
                def d2(a, f):
                    for u in (1, 2, 3): a.plot([t["Design flow / mean"] for t in table if t["Machines"] == u], [t["USD/MWh"] for t in table if t["Machines"] == u], lw=2, label=f"{u} machine" + ("s" if u > 1 else ""))
                    a.set(xlabel="Design flow / mean flow", ylabel="Cost of electricity, USD/MWh"); a.legend(frameon=False)
                z.writestr("figure_best_size.png", png(d2))
            z.writestr("READ_ME.txt", f"{NOTE}\nFlow curve: {flat['Flow curve']}\nSources: HydroRIVERS (Lehner and Grill 2013), GloFAS v4 through Open-Meteo, ESHA guide (2004), RETScreen, ORNL/TM-2015/471, IRENA (2026), Ogayar and Vidal (2009), turbine data of ANDRITZ and Voith.\nWrite every caption in your own words, and name the source of your prices.\n")
        return b.getvalue()
    data = pack(STAMP, json.dumps(flat, default=float), S.get("hy_table"), S.get("hy_storage"))
    st.download_button("Download my design (ZIP: Excel, pictures, JSON)", data, file_name="my_water_turbine.zip", mime="application/zip", type="primary", icon="⬇️")
    if not S.get("hy_table"): st.info("Open step 4 once: then all sizes and one more picture are also in your files. The same for step 5 and pumped storage.")
st.caption(NOTE + " Results of this page are a start, not a decision.")
