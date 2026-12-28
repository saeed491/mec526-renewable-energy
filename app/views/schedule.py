import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
from release import is_open

setup()
st.title("Schedule")
DATES = ["Mon 4 Jan", "Wed 6 Jan", "Mon 11 Jan", "Wed 13 Jan", "Mon 18 Jan", "Wed 20 Jan", "Mon 25 Jan", "Wed 27 Jan", "Mon 1 Feb", "Wed 3 Feb", "Mon 8 Feb", "Wed 10 Feb"]
st.caption("Winter 2026-27: 12 sessions in 6 weeks, Monday and Wednesday, 18:00 to 22:00. Changes are on Blackboard. The time of sessions 11 and 12 can change if Ramadan has started.")
st.dataframe([{"Week": w, "Session": n, "Date": DATES[n - 1], "Page": "🔓 open" if is_open(n) else "🔒 later", "Topic": t, "Lab": lab} for w, n, t, lab in SESSIONS],
             hide_index=True, width="stretch", height=460)
st.markdown("Open a session in the menu on the left. There you find its lecture films, videos, slides, notes, notebooks and questions.")
st.markdown("**Course book:** B. K. Hodge, *Alternative Energy Systems and Applications*, 2nd edition, Wiley.")
