import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
import plotly.graph_objects as go

setup()
st.title("Session 1 · Learn")
S = ["1 Power and energy", "2 Your countries", "3 From fuel to service", "4 Why the Earth is warm", "5 CO₂ avoided", "6 From land to a score"]
sec = st.radio("Section", S, horizontal=True, label_visibility="collapsed")

if sec == S[0]:
    st.markdown("**Power** tells how fast energy flows, in W, kW, MW or GW. **Energy** is the amount that flows in a time, in kWh, GWh or TWh.")
    st.latex(r"\text{energy} = \text{power}\times\text{time}\qquad 1\ \text{kWh} = 3.6\ \text{MJ}\qquad 1\ \text{TWh} = 10^9\ \text{kWh}")
    st.markdown("A plant does not run at full power all year. The **capacity factor** compares the real energy of one year with full power for all 8760 hours:")
    st.latex(r"CF = \frac{E}{P\cdot 8760\ \text{h}}")
    st.markdown("**Try it:** a plant of 100 MW.")
    e = st.slider("Energy in one year, GWh", 50, 850, 190, 10)
    c = st.columns(3)
    c[0].metric("Capacity factor", f"{100 * e / 876:.1f} %"); c[1].metric("Full load hours", f"{e * 10:,} h"); c[2].metric("Average power", f"{e * 1000 / 8760:.0f} MW")
    box("190 GWh gives 21.7 %. The value is low because of the night, not because the plant is bad.")
elif sec == S[1]:
    d = latest().sort_values("renewable_pct")
    a, b = st.columns(2)
    for col, k, t, clr in ((a, "renewable_pct", "Renewable share of electricity, %", TEAL), (b, "g_per_kwh", "Emissions, g CO₂e per kWh", ORANGE)):
        with col:
            st.markdown(f"**{t}**")
            f = go.Figure(go.Bar(x=d[k], y=d.country, orientation="h", marker_color=clr, text=[f"{v:.0f}" for v in d[k]], textposition="outside", cliponaxis=False))
            f.update_xaxes(visible=False)
            chart(f, 400)
    st.caption(DATA_NOTE)
    box("Compare Lebanon and Armenia. Lebanon has the larger renewable share, but also the higher emissions. It burns oil for much of the rest, while Armenia has a nuclear plant and gas. One number is not enough to describe a country.")
elif sec == S[2]:
    st.markdown("Nobody needs a kWh. People need a cool room, light or clean water. Between the fuel and this service, energy is lost in most steps. Calculate from right to left.")
    c = st.columns(3)
    eta = c[0].slider("Efficiency of the gas plant, %", 30, 62, 50); g = c[1].slider("Electricity that arrives, %", 80, 99, 93); cop = c[2].slider("COP of the air conditioner", 2.0, 6.0, 3.5, 0.1)
    e1 = 1 / cop; e2 = e1 / (g / 100); e3 = e2 / (eta / 100)
    m = st.columns(4)
    for col, l, v in zip(m, ("Gas", "Plant output", "At the building", "Cooling"), (e3, e2, e1, 1)):
        col.metric(l, f"{v:.3f} kWh")
    st.latex(rf"\text{{gas}} = \frac{{1}}{{{cop:.1f}\times{g/100:.2f}\times{eta/100:.2f}}} = {e3:.3f}\ \text{{kWh}}")
    box("The COP is larger than 1 because the machine moves heat from inside to outside. It does not create cold from nothing.")
elif sec == S[3]:
    st.markdown("The Earth catches sunlight on a disc and gives heat radiation back from its whole surface. In balance:")
    st.latex(r"\frac{S\,(1-a)}{4} = \sigma T^4")
    a = st.slider("Reflected share a", 0.10, 0.60, 0.30, 0.01)
    q = 1361 * (1 - a) / 4; T = (q / 5.670374e-8) ** 0.25
    c = st.columns(3)
    c[0].metric("Absorbed sunlight", f"{q:.0f} W/m²"); c[1].metric("Temperature without greenhouse gases", f"{T:.0f} K ({T - 273.15:.0f} °C)"); c[2].metric("Real mean at the surface", "288 K (15 °C)")
    st.markdown("The atmosphere makes the difference. Water vapour, CO₂ and other gases let most of the sunlight pass but absorb a part of the heat radiation, and send some of it back to the ground.")
    st.markdown("**More CO₂** makes this stronger. A simple formula gives the change of the balance, the radiative forcing:")
    st.latex(r"\Delta F = 5.35\,\ln\frac{C}{C_0}\quad\text{in W/m}^2,\qquad C_0 = 278\ \text{ppm}")
    x = list(range(278, 1001, 6)); f = go.Figure(go.Scatter(x=x, y=[forcing(v) for v in x], line=dict(color=TEAL, width=3), name="forcing", showlegend=False))
    f.add_scatter(x=[425.62], y=[forcing(425.62)], mode="markers+text", text=["2025"], textposition="top left", marker=dict(size=12, color=ORANGE), showlegend=False)
    f.update_xaxes(title="CO₂, ppm", gridcolor="#E3EAEC"); f.update_yaxes(title="forcing, W/m²", gridcolor="#E3EAEC"); chart(f, 340)
    st.caption("CO₂ of 2025: NOAA, gml.noaa.gov/aggi. Formula: Myhre and others 1998, doi.org/10.1029/98GL01908")
elif sec == S[4]:
    st.markdown("The avoided emission is the difference between what is replaced and what the new plant causes over its life:")
    st.latex(r"\text{avoided} = E\,(e_\text{replaced} - e_\text{new})")
    e = st.slider("New solar electricity, GWh", 1, 1000, 1)
    c = st.columns(2)
    c[0].metric("If it replaces the UAE average mix (467.5 g/kWh)", f"{e * 419.5:,.0f} t CO₂e"); c[1].metric("If it replaces gas in the UAE (about 675 g/kWh)", f"{e * 627:,.0f} t CO₂e")
    st.markdown("At noon the operator reduces the gas plants, not the nuclear plant. So the second value is closer to reality. Always write what you assumed.")
    st.caption("Mix and solar (48 g/kWh): Ember and Our World in Data, 2024. Gas: our estimate from this mix, which has 68 % gas.")
else:
    st.markdown("Each property of the land becomes a **mark** between 0 and 1. You choose the value that earns 0 and the value that earns 1.")
    st.latex(r"u = \frac{x - x_\text{zero}}{x_\text{one} - x_\text{zero}}\qquad \text{score} = 100\sum w_i u_i\qquad \sum w_i = 1")
    k = st.selectbox("Layer", list(LIMITS)); z, o = LIMITS[k]
    lo, hi = min(z, o), max(z, o); r = (hi - lo) * 0.3; x = [max(0, lo - r) + i * (hi + r - max(0, lo - r)) / 100 for i in range(101)]
    f = go.Figure(go.Scatter(x=x, y=[mark(v, z, o) for v in x], line=dict(color=TEAL, width=3), showlegend=False))
    f.update_xaxes(title=k, gridcolor="#E3EAEC"); f.update_yaxes(title="mark", range=[-0.05, 1.08], gridcolor="#E3EAEC"); chart(f, 320)
    st.markdown("Water, cities, steep ground and protected areas get no score. They are **excluded** first, so a protected area with strong sun cannot win.")
    box("A score is a first screening. It does not know who owns the land, if the grid has free capacity or if people nearby agree.", "warn")
