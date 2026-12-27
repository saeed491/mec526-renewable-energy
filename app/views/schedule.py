import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
from release import is_open

setup()
st.title("Schedule")
st.caption("12 sessions in 6 weeks, 4 hours each. The exact dates are on Blackboard.")
st.dataframe([{"Week": w, "Session": n, "Topic": t, "Lab": lab, "On this page": "🔓 open" if is_open(n) else "🔒 later"} for w, n, t, lab in SESSIONS],
             hide_index=True, width="stretch", height=460)
st.markdown("Open a session in the menu on the left. There you find its lecture films, videos, slides, notes, notebooks and questions.")
st.markdown("**Course book:** B. K. Hodge, *Alternative Energy Systems and Applications*, 2nd edition, Wiley.")
