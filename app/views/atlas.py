import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
import base64
import plotly.graph_objects as go

setup()
st.title("Energy atlas")
st.markdown("Every colour is the work of a student. Yellow land has a high score, dark blue land a low one, grey land is excluded.")
TECH = {"Solar PV": "solar", "Wind": "wind", "Hydropower": "hydro", "Pumped storage": "storage", "Geothermal": "geothermal", "Biomass": "biomass", "Hydrogen": "hydrogen"}
tech = st.radio("Layer", list(TECH), horizontal=True)
rows, layers, pts = [], [], []
names = {c["iso3"]: c["name"] for c in json.load(open(ROOT / "countries" / "index.json"))}
for iso, name in names.items():
    d = ROOT / "countries" / iso / TECH[tech]
    if not all((d / f).exists() for f in ("map.png", "map.json", "summary.json", "sites.geojson")):
        continue
    (s, w), (n, e) = json.load(open(d / "map.json"))["bounds"]
    img = "data:image/png;base64," + base64.b64encode((d / "map.png").read_bytes()).decode()
    layers.append(dict(sourcetype="image", source=img, coordinates=[[w, n], [e, n], [e, s], [w, s]], opacity=0.85))
    j = json.load(open(d / "summary.json"))
    fs = json.load(open(d / "sites.geojson"))["features"]
    rows.append({"Country": name, "Land with a score of 70 or more, km²": j.get("high_km2"), "Excluded land, %": j.get("excluded_percent"),
                 "Best site": f"{fs[0]['geometry']['coordinates'][1]:.2f}° N, {fs[0]['geometry']['coordinates'][0]:.2f}° E" if fs else "",
                 "Reason for the weights": j.get("reason_for_weights", "")})
    for f in fs:
        x, y = f["geometry"]["coordinates"]
        pts.append((x, y, f"<b>{name}</b><br>" + "<br>".join(f"{k.replace('_', ' ')}: {v}" for k, v in f["properties"].items())))
if not rows:
    st.info(f"No {tech} map is uploaded yet. The first ones appear here when students upload their results.")
fig = go.Figure(go.Scattermap(lon=[p[0] for p in pts] or [None], lat=[p[1] for p in pts] or [None], text=[p[2] for p in pts], hoverinfo="text",
                              mode="markers", marker=dict(size=13, color="#C2410C")))
if pts:
    lo, la = [p[0] for p in pts], [p[1] for p in pts]
    ctr, zoom = dict(lon=(min(lo) + max(lo)) / 2, lat=(min(la) + max(la)) / 2), 5.5 if len(rows) == 1 else 3.3
else:
    ctr, zoom = dict(lon=36, lat=34), 3.2
fig.update_layout(map=dict(style="open-street-map", center=ctr, zoom=zoom, layers=layers), height=560, margin=dict(l=0, r=0, t=0, b=0))
st.plotly_chart(fig, width="stretch")
if rows:
    st.caption("Orange points are the best sites. Move the mouse over a point to see its values.")
    st.dataframe(rows, hide_index=True, width="stretch")
box("A score is a first screening. It is not validated, and a high score does not show that the land is available.", "warn")
