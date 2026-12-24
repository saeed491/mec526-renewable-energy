import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *

setup()
st.title("Session 1 · Solve")
st.caption("Type your own numbers. The steps are the same as in the notes. Use this page to check your hand calculation.")
S = ["Capacity factor", "PV for a building", "Land for PV", "CO₂ forcing", "CO₂ avoided", "Score of a place"]
s = st.radio("Solver", S, horizontal=True, label_visibility="collapsed")

if s == S[0]:
    c = st.columns(2); P = c[0].number_input("Power, MW", 0.1, 10000.0, 100.0); E = c[1].number_input("Energy in one year, GWh", 0.0, 90000.0, 190.0)
    full = P * 8.76
    st.latex(rf"E_\text{{full}} = {P:g}\ \text{{MW}}\times 8760\ \text{{h}} = {full:,.1f}\ \text{{GWh}}")
    st.latex(rf"CF = {E:g} / {full:,.1f} = {E/full:.3f}")
    st.latex(rf"\text{{full load hours}} = {E:g}\times 1000 / {P:g} = {E*1000/P:,.0f}\ \text{{h}}")
    if E > full: st.error("The capacity factor is above 1. This is not possible. Check the units.")
elif s == S[1]:
    c = st.columns(5); A = c[0].number_input("Floor area, m²", 1.0, 1e6, 2000.0); q = c[1].number_input("Use, kWh per m² and year", 1.0, 1000.0, 180.0); y = c[2].number_input("PV yield, kWh per kW", 500.0, 2500.0, 1700.0); a = c[3].number_input("PV area, m² per kW", 1.0, 20.0, 5.0); r = c[4].number_input("Free roof, m²", 0.0, 1e6, 800.0)
    D = A * q; P = D / y; need = P * a
    st.latex(rf"\text{{demand}} = {A:g}\times{q:g} = {D:,.0f}\ \text{{kWh per year}}"); st.latex(rf"P = {D:,.0f}/{y:g} = {P:,.1f}\ \text{{kW}}"); st.latex(rf"\text{{area}} = {P:,.1f}\times{a:g} = {need:,.0f}\ \text{{m}}^2")
    st.metric("The roof covers", f"{100 * r / need:.0f} % of the yearly demand")
    st.caption("This is a yearly balance. At night the building still needs the grid or a battery. More than 100 % means that there is energy left over the year.")
elif s == S[2]:
    c = st.columns(4); E = c[0].number_input("Electricity, TWh per year", 0.01, 5000.0, 17.0); y = c[1].number_input("PV yield, kWh per kW", 500.0, 2500.0, 1700.0); h = c[2].number_input("Land, hectares per MW", 0.1, 10.0, 1.0); A = c[3].number_input("Country area, km²", 1.0, 2e7, 70000.0)
    P = E * 1e9 / y / 1e6; L = P * 1000 * h / 100
    st.latex(rf"P = {E:g}\times10^9 / {y:g} = {P*1e6:,.0f}\ \text{{kW}} = {P:.2f}\ \text{{GW}}"); st.latex(rf"\text{{land}} = {P*1000:,.0f}\ \text{{MW}}\times{h:g}\ \text{{ha}} / 100 = {L:,.1f}\ \text{{km}}^2")
    st.metric("Share of the country", f"{100 * L / A:.2f} %")
elif s == S[3]:
    c = st.columns(2); C0 = c[0].number_input("C₀, ppm", 100.0, 2000.0, 278.0); C = c[1].number_input("C, ppm", 100.0, 5000.0, 425.6)
    st.latex(rf"\Delta F = 5.35\,\ln({C:g}/{C0:g}) = 5.35\times{math.log(C/C0):.3f} = {forcing(C, C0):.2f}\ \text{{W/m}}^2")
    st.caption("Each doubling of CO₂ gives the same forcing, about 3.7 W/m².")
elif s == S[4]:
    c = st.columns(3); E = c[0].number_input("New electricity, GWh", 0.001, 1e6, 1.0); old = c[1].number_input("Replaced, g per kWh", 0.0, 1500.0, 486.0); new = c[2].number_input("New plant, g per kWh", 0.0, 1500.0, 50.0)
    st.latex(rf"({old:g} - {new:g})\ \text{{g/kWh}}\times {E:g}\times10^6\ \text{{kWh}} = {(old-new)*E:,.1f}\ \text{{t CO}}_2\text{{e}}")
    if new > old: st.warning("The result is negative: the new plant causes more than it replaces.")
else:
    c = st.columns(4); d = (1700.0, 3.0, 10.0, 5.0); v = {k: c[i].number_input(k, 0.0, 5000.0, d[i], key="v" + k) for i, k in enumerate(LIMITS)}
    w0 = {k: c[i].number_input("Weight", 0.0, 1.0, WEIGHTS[k], 0.05, key="w" + k) for i, k in enumerate(LIMITS)}
    t = sum(w0.values())
    if t == 0: st.error("At least one weight must be above 0."); st.stop()
    if abs(t - 1) > 1e-6: st.warning(f"Your weights add up to {t:.2f}. They are divided by this sum so that they add up to 1.")
    w = {k: x / t for k, x in w0.items()}; m, sc = score(v, w)
    st.table([{"Layer": k, "Value": f"{v[k]:g}", "0 at": f"{LIMITS[k][0]}", "1 at": f"{LIMITS[k][1]}", "Mark": f"{m[k]:.3f}", "Weight": f"{w[k]:.3f}", "Mark × weight": f"{m[k]*w[k]:.3f}"} for k in LIMITS])
    st.metric("Score", f"{sc:.1f}")
