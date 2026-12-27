import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
from release import is_open, PLAYLIST

setup()
st.title("MEC 526 Renewable Energy")
st.caption(f"Abu Dhabi University · Winter 2026-27 · {NAME} · {MAIL}")
st.markdown("Each student maps the renewable energy of one country. Together the countries make one regional energy atlas.")

n_all = len(list((ROOT / "countries").glob("*/settings.yaml")))
n_done = len(list((ROOT / "countries").glob("*/solar/map.png")))
c = st.columns(3)
c[0].metric("Countries in the atlas", n_all)
c[1].metric("Solar maps finished", n_done)
c[2].metric("Sessions open", f"{sum(is_open(s[1]) for s in SESSIONS)} of {len(SESSIONS)}")

a, b = st.columns(2)
with a:
    st.subheader("What you do in this course")
    st.markdown("""
1. **Learn** the physics of one source of energy.
2. **Download** real data for your country and build one layer of its map in Google Colab.
3. **Upload** your results to GitHub. Your country appears on the atlas map.
4. **Design** a solar tower plant with a supercritical CO₂ cycle at your best site.
5. **Write** a research article from your results and present it.
""")
with b:
    st.subheader("What is in this app")
    st.markdown("""
| Page | Use |
|---|---|
| **Start here** | First steps in Colab and GitHub |
| **Schedule** | The 12 sessions and what is open |
| **Sessions** | Lecture films, videos, slides, notes, notebooks and questions |
| **Atlas map** | The maps that students have finished |
| **Country data** | Electricity of your country since 2000 |
| **Practice** | Learn, solve with your numbers, simulate, practice and quiz |
""")
x = st.columns(4)
x[0].page_link("views/start.py", label="New? Start here", icon="🚀")
x[1].page_link("views/schedule.py", label="See the schedule", icon="📅")
x[2].page_link("views/atlas.py", label="Open the atlas map", icon="🗺️")
x[3].page_link(PLAYLIST, label="Lecture films on YouTube", icon="🎓")
