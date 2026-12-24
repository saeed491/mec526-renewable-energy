"""MEC 526 course app. Dr. Muhammad Saeed, saeed.aarib@gmail.com
Router: each page is one file in views/. Add a session by adding its four views and one line below."""
import streamlit as st
from common import sidebar

st.set_page_config(page_title="MEC 526 Renewable Energy", page_icon="☀️", layout="wide")


def P(file, title, icon, default=False):
    return st.Page(f"views/{file}.py", title=title, icon=icon, default=default, url_path=file)


def session(code):
    return [P(f"{code}_learn", "Learn", "📘"), P(f"{code}_solve", "Solve", "🧮"),
            P(f"{code}_simulate", "Simulate", "🎬"), P(f"{code}_practice", "Practice & quiz", "✏️")]


nav = st.navigation({
    "Course": [P("home", "Home", "🏠", default=True), P("start", "Start here: Colab and GitHub", "🚀"),
               P("schedule", "Schedule & downloads", "📅")],
    "Energy atlas": [P("atlas", "Atlas map", "🗺️"), P("countries", "Country data", "🌍")],
    "S01 · Energy and climate": session("s01"),
})
sidebar()
nav.run()
