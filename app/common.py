"""Shared helpers for the MEC 526 app: paths, schedule, styling, score formula, practice and quiz engine."""
import json, math, pathlib, random, time

import pandas as pd
import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAME, MAIL = "Dr. Muhammad Saeed", "saeed.aarib@gmail.com"
GITHUB = "https://github.com/saeed491/mec526-renewable-energy"
COLAB = "https://colab.research.google.com/github/saeed491/mec526-renewable-energy/blob/main"
INK, TEAL, ORANGE, GREY = "#16323B", "#1F6F78", "#D9822B", "#5A6F76"
SOURCES = {"gas": "#C9B6A0", "oil": "#8D7B68", "coal": "#4A4A4A", "nuclear": "#8E6BBF",
           "hydro": "#1D5C8F", "solar": "#E9A820", "wind": "#4C9FB5", "biofuel": "#6A994E"}

# week, session, topic, lab, ready
SESSIONS = [
    (1, 1, "Energy, climate and your country", "Energy profile of your country", True),
    (1, 2, "Solar radiation and PV output", "Solar map", False),
    (2, 3, "PV systems, cost and life cycle", "Cost of electricity at your site", False),
    (2, 4, "Solar tower 1: site, mirrors, receiver, storage", "Size the mirror field", False),
    (3, 5, "Solar tower 2: heat exchanger and supercritical CO₂ cycle", "Parametric study of the cycle", False),
    (3, 6, "Midterm. Wind energy 1", "Wind speed and power", False),
    (4, 7, "Wind energy 2", "Wind map", False),
    (4, 8, "Hydropower and pumped storage", "Hydropower map", False),
    (5, 9, "Geothermal energy, waste heat, biomass", "Your own choice of layer", False),
    (5, 10, "Hydrogen, fuel cells, storage and the grid", "Storage for your country", False),
    (6, 11, "Wave energy, nuclear, new developments", "Combine the atlas, article clinic", False),
    (6, 12, "Student presentations", "", False),
]
# session -> notes, slides, questions, notebook
MATERIALS = {
    1: ("notes/Session_01_Notes.docx", "slides/Session_01_Slides.pdf", "questions/Session_01_Practice_Questions.docx",
        "notebooks/00_country_energy_profile.ipynb"),
    2: (None, None, None, "notebooks/01_solar_map.ipynb"),
}

CSS = """<style>
.block-container {padding-top: 1.8rem;}
div[data-testid="stMetric"] {background: #EAF1F2; border-radius: 8px; padding: 10px 14px;}
.box {background: #EAF1F2; border-radius: 8px; padding: 12px 16px; margin: 8px 0;}
.warn {background: #FBF0E4; border-radius: 8px; padding: 12px 16px; margin: 8px 0;}
</style>"""


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def box(text, kind="box"):
    st.markdown(f'<div class="{kind}">{text}</div>', unsafe_allow_html=True)


def sidebar():
    with st.sidebar:
        st.markdown("---")
        st.markdown(f"**{NAME}**  \n[{MAIL}](mailto:{MAIL})")
        st.caption(f"Abu Dhabi University · [GitHub page]({GITHUB})")


def chart(fig, height=380, **k):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white",
                      font=dict(color=INK, size=14), legend=dict(orientation="h", y=1.12), **k)
    st.plotly_chart(fig, width="stretch")


@st.cache_data
def electricity():
    return pd.read_csv(ROOT / "app" / "files" / "electricity.csv")


def latest():
    d = electricity()
    return d.sort_values("year").groupby("iso3").tail(1).reset_index(drop=True)


DATA_NOTE = "Data: Our World in Data (Ember, Energy Institute), version April 2026, CC BY 4.0"

# ---------------------------------------------------------------- score, same limits as notebook 01
LIMITS = {"PV output, kWh per kW": (1000, 1900), "Slope, degrees": (10, 1), "Distance to grid, km": (40, 2), "Distance to road, km": (20, 1)}
WEIGHTS = {"PV output, kWh per kW": 0.50, "Slope, degrees": 0.15, "Distance to grid, km": 0.25, "Distance to road, km": 0.10}


def mark(x, zero, one):
    return min(1.0, max(0.0, (x - zero) / (one - zero)))


def score(values, weights=None):
    w = weights or WEIGHTS
    m = {k: mark(values[k], *LIMITS[k]) for k in LIMITS}
    return m, 100 * sum(w[k] * m[k] for k in m)


def forcing(c, c0=278.0):
    return 5.35 * math.log(c / c0)


# ---------------------------------------------------------------- practice and quiz
def close(a, b):
    return a is not None and math.isclose(a, b, rel_tol=0.01, abs_tol=1e-6)


def practice_page(bank, tag, quiz_n=5, minutes=12):
    mode = st.radio("Mode", ["Practice, with hints and solutions", f"Quiz, {quiz_n} questions in {minutes} minutes"],
                    horizontal=True, label_visibility="collapsed", key=f"{tag}_mode")
    if mode.startswith("Practice"):
        kind = st.selectbox("Type of problem", list(bank), key=f"{tag}_sel")
        new = st.button("New numbers", key=f"{tag}_new")
        if new or st.session_state.get(f"{tag}_kind") != kind:
            st.session_state[f"{tag}_prob"] = bank[kind](random.Random())
            st.session_state[f"{tag}_kind"] = kind
            st.session_state[f"{tag}_tries"] = 0
            st.session_state[f"{tag}_n"] = st.session_state.get(f"{tag}_n", 0) + 1
        p = st.session_state[f"{tag}_prob"]
        box(p["text"])
        a = st.number_input(f"Your answer ({p['unit']})", value=None, placeholder="type a number", format="%.4f",
                            key=f"{tag}_ans{st.session_state[f'{tag}_n']}")
        done = False
        if st.button("Check", type="primary", key=f"{tag}_check"):
            if a is None:
                st.warning("Type a number first.")
            else:
                st.session_state[f"{tag}_tries"] += 1
                done = close(a, p["answer"])
                (st.success if done else st.error)(f"Correct: {p['answer']:.4g} {p['unit']}" if done else "Not correct yet. Check the units and try again.")
        with st.expander("Hint"):
            st.markdown(p["hint"])
        if done or st.session_state[f"{tag}_tries"] >= 2:
            with st.expander("Full solution"):
                st.markdown(p["solution"])
        else:
            st.caption("The full solution opens after a correct answer or two tries.")
    else:
        if st.button("Start new quiz", type="primary", key=f"{tag}_qnew") or f"{tag}_quiz" not in st.session_state:
            r = random.Random()
            st.session_state[f"{tag}_quiz"] = [(k, bank[k](r)) for k in r.sample(list(bank), min(quiz_n, len(bank)))]
            st.session_state[f"{tag}_t0"] = time.time()
            st.session_state[f"{tag}_qn"] = st.session_state.get(f"{tag}_qn", 0) + 1
        q, n = st.session_state[f"{tag}_quiz"], st.session_state[f"{tag}_qn"]
        st.caption(f"{len(q)} questions, about {minutes} minutes, no hints. The quiz is for your own training. Nothing is saved.")
        with st.form(f"{tag}_form{n}"):
            ans = []
            for i, (k, p) in enumerate(q, 1):
                st.markdown(f"**{i}.** {p['text']}")
                ans.append(st.number_input(f"Answer {i} ({p['unit']})", value=None, format="%.4f", key=f"{tag}_q{n}_{i}", placeholder="type a number"))
            sent = st.form_submit_button("Submit quiz", type="primary")
        if sent:
            s = int(time.time() - st.session_state[f"{tag}_t0"])
            good = [close(a, p["answer"]) for (k, p), a in zip(q, ans)]
            st.metric("Score", f"{sum(good)} / {len(q)}")
            st.caption(f"Time: {s // 60} min {s % 60} s")
            st.table([{"Question": k, "Your answer": "none" if a is None else f"{a:.4g}", "Correct answer": f"{p['answer']:.4g} {p['unit']}",
                       "Result": "correct" if g else "wrong"} for (k, p), a, g in zip(q, ans, good)])
            with st.expander("Solutions"):
                for i, (k, p) in enumerate(q, 1):
                    st.markdown(f"**{i}.** {p['solution']}")
