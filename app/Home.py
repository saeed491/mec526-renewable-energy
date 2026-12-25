"""MEC 526 course app. Dr. Muhammad Saeed, saeed.aarib@gmail.com
Router: each page is one file in views/. Sessions show the material of app/content. The switches are in the Streamlit secrets, see release.py."""
import streamlit as st
from common import SESSIONS, sidebar
from release import is_open
from views.session import show

st.set_page_config(page_title="MEC 526 Renewable Energy", page_icon="☀️", layout="wide")


def P(file, title, icon, default=False):
    return st.Page(f"views/{file}.py", title=title, icon=icon, default=default, url_path=file)


def session_page(n):
    def page():
        show(n)
    return st.Page(page, title=f"Session {n}", icon="🔓" if is_open(n) else "🔒", url_path=f"session{n}")


nav = {
    "Course": [P("home", "Home", "🏠", default=True), P("start", "Start here: Colab and GitHub", "🚀"), P("schedule", "Schedule", "📅")],
    "Sessions": [session_page(s[1]) for s in SESSIONS],
    "Design tools": [P("designer", "Plant designer", "🗼")],
    "Energy atlas": [P("atlas", "Atlas map", "🗺️"), P("countries", "Country data", "🌍")],
}
if is_open(1):
    nav["Practice for session 1"] = [P("s01_learn", "Learn", "📘"), P("s01_solve", "Solve", "🧮"), P("s01_simulate", "Simulate", "🎛️"), P("s01_practice", "Practice & quiz", "✏️")]
nav[" "] = [P("lecturer", "Lecturer", "🔑")]
page = st.navigation(nav, expanded=True)
sidebar()
page.run()
