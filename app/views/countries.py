import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
import plotly.graph_objects as go

setup()
st.title("Country data")
d, last = electricity(), latest()
t = st.tabs(["One country", "Compare all countries"])
with t[0]:
    names = sorted(last.country)
    c = st.selectbox("Country", names, index=names.index("United Arab Emirates"))
    q, l = d[d.country == c], last[last.country == c].iloc[0]
    m = st.columns(4)
    m[0].metric(f"Electricity in {l.year}", f"{l.total:.1f} TWh")
    m[1].metric("Renewable share", f"{l.renewable_pct:.1f} %")
    m[2].metric("Emissions, g CO₂e per kWh", f"{l.g_per_kwh:.0f}")
    m[3].metric("Each person, kWh per year", f"{l.kwh_per_person:,.0f}")
    fig = go.Figure()
    for s, col in SOURCES.items():
        if q[s].fillna(0).max() > 0.005 * q.total.max():
            fig.add_scatter(x=q.year, y=q[s].fillna(0), name=s, stackgroup="a", line=dict(width=0, color=col), fillcolor=col)
    fig.update_yaxes(title="TWh per year", gridcolor="#E3EAEC")
    chart(fig, 420)
    st.caption(DATA_NOTE + ". Sources below 0.5 % of the total are left out.")
with t[1]:
    what = {"Renewable share, %": "renewable_pct", "Emissions, g CO₂e per kWh": "g_per_kwh", "Electricity for each person, kWh per year": "kwh_per_person", "Total electricity, TWh per year": "total"}
    k = st.selectbox("Compare", list(what))
    r = last.sort_values(what[k])
    fig = go.Figure(go.Bar(x=r[what[k]], y=r.country, orientation="h", marker_color=TEAL, text=[f"{v:,.0f}" for v in r[what[k]]], textposition="outside", cliponaxis=False))
    fig.update_xaxes(visible=False)
    chart(fig, 420)
    st.caption(DATA_NOTE + ". Latest year: " + ", ".join(f"{r.iso3} {r.year}" for r in last.itertuples()))
