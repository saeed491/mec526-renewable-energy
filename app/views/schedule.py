import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *

setup()
st.title("Schedule and downloads")
st.caption("12 sessions in 6 weeks, 4 hours each. The exact dates are on Blackboard.")
st.subheader("Material")
for n, (notes, slides, questions, nb) in MATERIALS.items():
    title = next(s[2] for s in SESSIONS if s[1] == n)
    c = st.columns([3, 1, 1, 1, 1])
    c[0].markdown(f"**Session {n}: {title}**")
    for col, label, f in ((c[1], "Notes", notes), (c[2], "Slides", slides), (c[3], "Questions", questions)):
        if f:
            col.download_button(label, (ROOT / f).read_bytes(), file_name=pathlib.Path(f).name, key=f, width="stretch")
    c[4].link_button("Notebook", f"{COLAB}/{nb}", type="primary", width="stretch")
st.caption("More material appears here during the course.")
st.subheader("Sessions")
st.dataframe([{"Week": w, "Session": n, "Topic": t, "Lab": lab, "App pages": "ready" if ok else "later"} for w, n, t, lab, ok in SESSIONS],
             hide_index=True, width="stretch", height=460)
st.markdown("**Course book:** B. K. Hodge, *Alternative Energy Systems and Applications*, 2nd edition, Wiley.")
