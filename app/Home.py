"""MEC 526 course app. Dr. Muhammad Saeed, saeed.aarib@gmail.com
Router: each page is one file in views/. Sessions show the material of app/content. The switches are in the Streamlit secrets, see release.py."""
import importlib, os, sys

import streamlit as st


def fresh():
    """After an update from GitHub the server can still hold old copies of our own files. Read them again when a file has changed."""
    for name in ("common", "release", "studies", "views.session"):
        m = sys.modules.get(name)
        if m is None or not getattr(m, "__file__", None):
            continue
        t = os.path.getmtime(m.__file__)
        if getattr(m, "_read_at", None) != t:
            m = importlib.reload(m)
            m._read_at = t


fresh()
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
    "Design tools": [P("designer", "Plant designer", "🗼"), P("turbine", "Wind turbine designer", "🌬️"), P("hydro", "Water turbine designer", "💧")],
    "Energy atlas": [P("process", "UAE: the whole process", "🧭"), P("uae", "UAE energy sites", "📍"), P("atlas", "Atlas map", "🗺️"), P("countries", "Country data", "🌍")],
}
if is_open(1):
    nav["Practice for session 1"] = [P("s01_learn", "Learn", "📘"), P("s01_solve", "Solve", "🧮"), P("s01_simulate", "Simulate", "🎛️"), P("s01_practice", "Practice & quiz", "✏️")]
nav[" "] = [P("lecturer", "Lecturer", "🔑")]
page = st.navigation(nav, expanded=True)
sidebar()
page.run()
