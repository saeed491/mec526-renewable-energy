import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import base64, io
from common import *
from release import *
import numpy as np
import plotly.graph_objects as go

setup()
st.title("UAE energy sites")
st.markdown("The class example: where in the UAE are good places for the sun and for the wind? Choose a place and send it to a design tool.")
if not is_open(2):
    st.info("🔒 This page opens with session 2. Your lecturer opens it during the course.")
    with st.expander("Lecturer: open it with your password"):
        with st.form("ue_login", border=False):
            w = st.text_input("Password", type="password")
            if st.form_submit_button("Open", type="primary"):
                time.sleep(1)
                if login(w):
                    st.rerun()
                st.error("Wrong password, or no password is set.")
    st.stop()
files = bundle({"id": "s02_uae", "session": 2})
if files is None:
    st.error("The maps cannot be opened. Please tell your lecturer.")
    st.stop()


@st.cache_resource(show_spinner="Opening the maps ...", max_entries=2)
def maps(stamp, _files):
    z = np.load(io.BytesIO(_files["grid.npz"]))
    G = {k: z[k] for k in z.files}
    from pyproj import Transformer
    to, back = Transformer.from_crs("EPSG:4326", "EPSG:32640", always_xy=True), Transformer.from_crs("EPSG:32640", "EPSG:4326", always_xy=True)
    i, j = np.mgrid[5:783:10, 5:1004:10]                                       # one point every 5 km: the map can be clicked there
    m = G["inside"][i, j]
    lo, la = back.transform(float(G["x0"]) + 500 * (j[m] + 0.5), float(G["y0"]) - 500 * (i[m] + 0.5))
    img = {k[:-4]: "data:image/png;base64," + base64.b64encode(v).decode() for k, v in _files.items() if k.endswith(".png")}
    return G, to, lo, la, img, json.loads(_files["meta.json"])


G, TO, LO, LA, IMG, M = maps((CONTENT / "s02_uae.bin").stat().st_mtime, files)
S = st.session_state
LAYERS = {"Solar score": ("solar", "points"), "Wind score": ("wind", "points"), "Wind speed at 100 m": ("speed", "m/s"), "PV energy": ("pvout", "kWh for each kW, a year"), "Sunlight on flat ground": ("ghi", "kWh/m² a year"), "Distance to a power line": ("line", "km")}
S.setdefault("ue_lat", 23.99); S.setdefault("ue_lon", 51.752)


def at(lat, lon):
    x, y = TO.transform(lon, lat)
    i, j = int((float(G["y0"]) - y) // 500), int((x - float(G["x0"])) // 500)
    if not (0 <= i < 783 and 0 <= j < 1004) or not G["inside"][i, j]:
        return None
    return {k: float(G[k][i, j]) for k in G if G[k].ndim == 2 and k != "inside"}


def pick():
    e = S.get("ue_map") or {}
    p = (e.get("selection") or {}).get("points") or []
    if p and "lat" in p[0]:
        S["ue_lat"], S["ue_lon"] = round(p[0]["lat"], 3), round(p[0]["lon"], 3)


a, b = st.columns([1, 1.6], vertical_alignment="bottom")
tech = a.segmented_control("Which energy?", ["Solar", "Wind"], default="Wind", key="ue_tech") or "Wind"
names = list(LAYERS) if tech == "Solar" else ["Wind score", "Wind speed at 100 m", "Distance to a power line", "Solar score"]
names = [n for n in names if n not in (("Wind score", "Wind speed at 100 m") if tech == "Solar" else ())]
lay = b.selectbox("Map", names, key=f"ue_lay_{tech}")
key, unit = LAYERS[lay]
c = M["layers"][key]
PL = [p for p in M["places"] if p["kind"] == tech.lower()]
left, right = st.columns([1.7, 1], gap="large")
with left:
    (s_, w_), (n_, e_) = M["bounds"]
    fig = go.Figure()
    fig.add_scattermap(lon=LO, lat=LA, mode="markers", marker=dict(size=13, color="#000", opacity=0.01), hovertemplate="%{lat:.2f} N, %{lon:.2f} E<br>click to choose<extra></extra>", showlegend=False)
    if tech == "Solar":
        fig.add_scattermap(lon=[p[1] for p in M["plants"]], lat=[p[0] for p in M["plants"]], text=[p[2] for p in M["plants"]], mode="markers", marker=dict(size=7, color="#7A3E9D"), hovertemplate="%{text}<extra>OpenStreetMap</extra>", name="existing solar plants")
    fig.add_scattermap(lon=[p["lon"] for p in PL], lat=[p["lat"] for p in PL], text=[p["name"] for p in PL], mode="markers", marker=dict(size=14, color=ORANGE), hovertemplate="%{text}<extra></extra>", name="good places")
    fig.add_scattermap(lon=[S["ue_lon"]], lat=[S["ue_lat"]], mode="markers", marker=dict(size=19, color="#C1121F"), hovertemplate="your place<extra></extra>", name="your place")
    fig.add_scattermap(lon=[None], lat=[None], mode="markers", showlegend=False, marker=dict(size=1, color=[c["lo"]], cmin=c["lo"], cmax=c["hi"], colorscale=[[i / 8, q] for i, q in enumerate(c["colors"])], showscale=True, colorbar=dict(title=dict(text=unit, side="right"), thickness=14)))
    fig.update_layout(map=dict(style="carto-voyager", center=dict(lon=53.95, lat=24.25), zoom=6.35, layers=[dict(sourcetype="image", source=IMG[key], coordinates=[[w_, n_], [e_, n_], [e_, s_], [w_, s_]], opacity=0.8, below="traces")]), height=560, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=-0.02), clickmode="event+select")
    st.plotly_chart(fig, width="stretch", key="ue_map", on_select=pick, selection_mode="points")
    st.caption("Click on the map to choose a place (one point every 5 km), or type the coordinates. " + ("Grey land is excluded: homes, protected areas, airports, steep land, oil and gas, water. " if key in ("solar", "wind") else ""))
with right:
    def take():
        p = next((p for p in PL if p["name"] == S["ue_pick"]), None)
        if p:
            S["ue_lat"], S["ue_lon"] = p["lat"], p["lon"]
    st.selectbox("Start with a good place", [p["name"] for p in PL], index=None, placeholder="choose", key="ue_pick", on_change=take)
    q = st.columns(2)
    q[0].number_input("Latitude, north", 22.5, 26.2, step=0.01, format="%.3f", key="ue_lat"); q[1].number_input("Longitude, east", 51.4, 56.5, step=0.01, format="%.3f", key="ue_lon")
    v = at(S["ue_lat"], S["ue_lon"])
    if v is None:
        st.warning("This place is outside the land of the UAE on this map."); st.stop()
    score, free = v[tech.lower()], v["free_" + tech.lower()]
    q = st.columns(2)
    q[0].metric(f"{tech} score", f"{score:.0f}" if free >= 50 else "excluded", help="0 to 100, from the 100 m map of the Energy sites tool, mean of a cell of 500 m")
    q[1].metric("Free land in this cell", f"{free:.0f} %")
    rows = [("Mean wind speed at 100 m", f"{v['speed']:.1f} m/s"), ("Weibull shape k", f"{v['k']:.2f}"), ("Air density at 100 m", f"{v['rho']:.2f} kg/m³"), ("Energy of a PV plant", f"{v['pvout']:,.0f} kWh/kW a year".replace(",", " ")), ("Sunlight on flat ground", f"{v['ghi']:,.0f} kWh/m² a year".replace(",", " ")),
            ("Distance to a power line", f"{v['line']:.1f} km"), ("Distance to a paved road", f"{v['road']:.1f} km"), ("Slope", f"{v['slope']:.1f}°"), ("Height above the sea", f"{v['elevation']:.0f} m")]
    st.dataframe([{"Value": k, "Here": x} for k, x in rows], hide_index=True, width="stretch")
    if free < 50:
        box("Most of this cell is excluded in the screening. You can still design a plant here, but say so in your article.", "warn")
    why = f"Chosen on the page UAE energy sites: {S['ue_lat']:.3f} N, {S['ue_lon']:.3f} E, {tech.lower()} score {score:.0f}, {v['line']:.1f} km to a power line."
    if tech == "Wind":
        if not is_open(6):
            st.info("The Wind turbine designer opens with session 6.")
        elif st.button("Design a wind turbine here", type="primary", width="stretch", icon="🌬️"):
            d = dict(lat=S["ue_lat"], lon=S["ue_lon"], speed=round(v["speed"], 1), k=round(v["k"], 2), rho=round(v["rho"], 2), setting="Open land", v50=0.0, why=why)
            S.setdefault("wt_keep", {}).update(d); S.update({"wt_" + k: x for k, x in d.items()}); S["wt_step"] = "1 Place and wind"
            st.switch_page("views/turbine.py")
    else:
        if not is_open(4):
            st.info("The Plant designer opens with session 4.")
        elif st.button("Design a solar tower here", type="primary", width="stretch", icon="🗼"):
            S["ue_to_pd"] = dict(lat=S["ue_lat"], lon=S["ue_lon"], why=why)
            st.switch_page("views/designer.py")
        st.caption("The Plant designer then loads the hourly sunlight of this place from NASA POWER.")

st.markdown("---")
st.subheader("The good places")
R = [{"Place": p["name"].replace(" (near Al Sila)", ""), "Latitude": p["lat"], "Longitude": p["lon"], "Score": p["score"], "Power line, km": p["line"], "Road, km": p["road"],
      **({"Wind, m/s": p["speed"], "Best turbine": f"{p['W_m2']} W/m², rotor {p['rotor']} m, hub {p['hub']} m", "MWh a year": p["mwh"], "USD/MWh": p["usd_mwh"]} if tech == "Wind" else {"PV energy, kWh/kW": p["pvout"], "Slope, °": p["slope"]})} for p in PL]
st.dataframe(R, hide_index=True, width="stretch")
if tech == "Wind":
    st.caption("Best turbine: the cheapest rotor and tower for a generator of 4 500 kW, calculated with the Wind turbine designer. 7 % interest, 25 years, prices of the USA in 2023. The cost of the power line to the place is not included.")
    box("The windiest free place gives the cheapest electricity of the table, but its score is low: it is far from the power lines. The score and the cost answer two different questions. Which one is right for your country?")
t = M["stats"][tech.lower()]
q = st.columns(3)
q[0].metric("Score 70 or more", f"{t['high']:,} km²".replace(",", " ")); q[1].metric("Score 50 to 70", f"{t['medium']:,} km²".replace(",", " ")); q[2].metric("Excluded", f"{t['excluded']:.0f} %")
with st.expander("Where do the maps come from?"):
    st.markdown("""
- **Scores:** Energy sites tool of Dr. Muhammad Saeed, UAE runs of October 2026, 100 m cells. They use sun or wind, grid, roads, slope, sand, towns and excluded land. The class notebooks use a simpler method with fewer layers, so their scores are different.
- **Wind speed and Weibull k:** [Global Wind Atlas 4](https://globalwindatlas.info), DTU, CC BY 4.0, about 1 km cells here. The wind score uses version 3: the mean difference on this map is 0.03 m/s.
- **Sunlight and PV energy:** [Global Solar Atlas](https://globalsolaratlas.info), World Bank Group and Solargis, CC BY 4.0.
- **Power lines, roads, plants, and the background map:** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL (drawing of the background: CARTO). Lines can be missing.
- **Air density:** calculated from the height with 28.5 °C (teaching value).
""")
box("A score is a first screening. It is not validated, and a high score does not show that the land is available.", "warn")
