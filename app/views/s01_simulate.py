import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
import numpy as np
import plotly.graph_objects as go

setup()
st.title("Session 1 · Simulate")
S = ["The Earth finds its temperature", "Weights change the best site", "A country changes its electricity"]
s = st.radio("Simulation", S, horizontal=True, label_visibility="collapsed")


def play(fig, frames, height, prefix):
    fig.frames = frames
    fig.update_layout(updatemenus=[dict(type="buttons", direction="left", x=0, y=-0.18, xanchor="left", buttons=[
        dict(label="Play", method="animate", args=[None, dict(frame=dict(duration=70, redraw=True), fromcurrent=True, transition=dict(duration=0))]),
        dict(label="Pause", method="animate", args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])],
        sliders=[dict(x=0.2, len=0.8, y=-0.1, currentvalue=dict(prefix=prefix), steps=[dict(method="animate", label=f.name, args=[[f.name], dict(mode="immediate", frame=dict(duration=0, redraw=True))]) for f in frames])])
    chart(fig, height)


if s == S[0]:
    st.markdown("A simple model: one layer of atmosphere absorbs a share ε of the heat radiation from the ground and sends half of it back. The surface stores heat like a layer of water. Start cold or hot and watch the temperature move to the balance.")
    c = st.columns(3)
    eps = c[0].slider("Share ε absorbed by the atmosphere", 0.0, 1.0, 0.78, 0.01); T0 = c[1].slider("Start temperature, K", 200, 340, 230); a = c[2].slider("Reflected share of sunlight", 0.1, 0.6, 0.30, 0.01)
    sig = 5.670374e-8; q = 1361 * (1 - a) / 4; C = 1000 * 4186 * 50; dt = 86400 * 10; N = 1100
    T = np.empty(N); T[0] = T0
    for i in range(N - 1): T[i + 1] = T[i] + dt * (q - (1 - eps / 2) * sig * T[i] ** 4) / C
    yr = np.arange(N) * 10 / 365.25; Te = (q / ((1 - eps / 2) * sig)) ** 0.25
    m = st.columns(3); m[0].metric("Balance temperature", f"{Te:.0f} K ({Te - 273.15:.0f} °C)"); m[1].metric("Without atmosphere", f"{(q / sig) ** .25:.0f} K"); m[2].metric("Absorbed sunlight", f"{q:.0f} W/m²")
    idx = np.arange(0, N, 20); lo, hi = min(T.min(), Te) - 8, max(T.max(), Te) + 8
    fig = go.Figure([go.Scatter(x=[0, yr[-1]], y=[Te, Te], line=dict(color=GREY, dash="dash"), name="balance"), go.Scatter(x=yr[:1], y=T[:1], line=dict(color=ORANGE, width=4), name="surface temperature")])
    fig.update_xaxes(title="years", range=[0, yr[-1]], gridcolor="#E3EAEC"); fig.update_yaxes(title="K", range=[lo, hi], gridcolor="#E3EAEC")
    play(fig, [go.Frame(name=f"{yr[i]:.0f}" if k % 2 else f"{yr[i]:.1f}", data=[go.Scatter(x=yr[:i + 1:4], y=T[:i + 1:4])], traces=[1]) for k, i in enumerate(idx)], 460, "years: ")
    st.caption("ε = 0.78 is chosen so that the model gives about 288 K. Heat store: 50 m of water. This is a teaching model, not a climate forecast.")
elif s == S[1]:
    st.markdown("Site A has more sun. Site B is closer to the grid and the road. Move the weight of the sun and see which one wins. The other three weights keep their proportions to each other.")
    c = st.columns(2); d = {"A": (1800.0, 3.0, 30.0, 14.0), "B": (1600.0, 5.0, 4.0, 3.0)}; v = {}
    for col, n in zip(c, d):
        with col:
            st.markdown(f"**Site {n}**"); q = st.columns(4)
            v[n] = {k: q[i].number_input(k, 0.0, 3000.0, d[n][i], key=n + k) for i, k in enumerate(LIMITS)}
    k0 = list(LIMITS)[0]; rest = 1 - WEIGHTS[k0]
    W = lambda x: {k: x if k == k0 else (1 - x) * WEIGHTS[k] / rest for k in LIMITS}
    x = st.slider("Weight of PV output", 0.0, 1.0, 0.5, 0.01); X = np.linspace(0, 1, 201)
    Y = {n: np.array([score(v[n], W(z))[1] for z in X]) for n in v}; now = {n: score(v[n], W(x))[1] for n in v}
    m = st.columns(3); m[0].metric("Score of A", f"{now['A']:.1f}"); m[1].metric("Score of B", f"{now['B']:.1f}"); m[2].metric("Better site", "equal" if abs(now["A"] - now["B"]) < .05 else max(now, key=now.get))
    fig = go.Figure([go.Scatter(x=X, y=Y[n], name=f"Site {n}", line=dict(color=clr, width=3)) for n, clr in zip("AB", (ORANGE, TEAL))]); fig.add_vline(x=x, line=dict(color=GREY, dash="dash"))
    fig.update_xaxes(title="weight of PV output", gridcolor="#E3EAEC"); fig.update_yaxes(title="score", range=[0, 102], gridcolor="#E3EAEC"); chart(fig, 380)
    D = Y["A"] - Y["B"]; z = np.where(np.sign(D[:-1]) * np.sign(D[1:]) < 0)[0]
    box(f"The two sites change places at a weight of about {X[z[0]] + (X[1] - X[0]) * D[z[0]] / (D[z[0]] - D[z[0] + 1]):.2f}. Near this value the ranking is weak, so say it in your article." if len(z) else "With these numbers one site is better for every weight. This is a strong result.")
else:
    d = electricity(); names = sorted(d.country.unique()); c = st.selectbox("Country", names, index=names.index("United Arab Emirates")); q = d[d.country == c].set_index("year")
    K = [k for k in SOURCES if q[k].fillna(0).max() > 0.005 * q.total.max()]; Y = [int(y) for y in q.index]; top = q[K].max().max() * 1.15
    B = lambda y: go.Bar(x=[float(q.loc[y, k]) if q.loc[y, k] == q.loc[y, k] else 0 for k in K], y=K, orientation="h", marker_color=[SOURCES[k] for k in K])
    fig = go.Figure(B(Y[0])); fig.update_xaxes(title="TWh per year", range=[0, top], gridcolor="#E3EAEC")
    play(fig, [go.Frame(name=str(y), data=[B(y)]) for y in Y], 460, "year: ")
    st.caption(DATA_NOTE)
