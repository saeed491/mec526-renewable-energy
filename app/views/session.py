import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
from release import *


def show(n):
    setup()
    w, _, topic, lab = next(s for s in SESSIONS if s[1] == n)
    st.title(f"Session {n} · {topic}")
    st.caption(f"Week {w}" + (f" · Lab: {lab}" if lab else ""))
    if not is_open(n):
        return locked_note()
    if is_teacher() and n not in open_sessions():
        st.warning("Lecturer view. Students do not see this session yet.")
    if n == 4:
        st.page_link("views/designer.py", label="Open the Plant designer: size, study and optimize your own plant", icon="🗼")
    if n == 6:
        st.page_link("views/turbine.py", label="Open the Wind turbine designer: which turbine fits the wind of your place?", icon="🌬️")
    kinds = [k for k in KINDS if items(n, k)]
    if not kinds:
        return st.info("The material of this session follows.")
    k = st.segmented_control("Material", kinds, default=kinds[0], format_func=KINDS.get, label_visibility="collapsed", key=f"kind_{n}") or kinds[0]
    L = items(n, k)
    if k == "films":
        i = L[0] if len(L) == 1 else st.radio("Choose", L, format_func=lambda x: x["title"], horizontal=True, label_visibility="collapsed", key=f"it_{n}_{k}")
        st.subheader(i["title"])
        st.markdown(i.get("text", ""))
        a, _ = st.columns([4, 1])
        with a:
            st.video(f"https://www.youtube.com/watch?v={i['yt']}")
        a, b, _ = st.columns([1.3, 1.6, 2])
        a.link_button("Watch on YouTube", f"https://youtu.be/{i['yt']}", icon="▶️", width="stretch")
        b.link_button("All lecture films", PLAYLIST, icon="📺", width="stretch")
        return
    if k in ("videos", "slides", "notes"):
        i = L[0] if len(L) == 1 else st.radio("Choose", L, format_func=lambda x: x["title"], horizontal=True, label_visibility="collapsed", key=f"it_{n}_{k}")
        f = bundle(i)
        if f is None:
            return st.error("The file cannot be opened. Please tell your lecturer.")
        st.subheader(i["title"])
        if i.get("hold") and is_teacher():
            st.warning("Only you see this item. Students do not see it yet.")
        if i.get("text"):
            st.markdown(i["text"])
        if k == "videos":
            a, _ = st.columns([4, 1])
            with a:
                video(i, f)
        else:
            viewer(i, f)
        download(i, f)
    else:
        for i in L:
            f = bundle(i)
            with st.container(border=True):
                a, b = st.columns([3, 1], vertical_alignment="center")
                a.markdown(f"**{i['title']}**")
                with b:
                    if f is None:
                        st.caption("not available")
                    elif i.get("colab"):
                        st.link_button("Open in Colab", f"{COLAB}/{i['colab']}", type="primary", width="stretch")
                    else:
                        download(i, f)
        if k == "notebooks" and any(not i.get("colab") for i in L):
            st.markdown("Download the notebook. Then open [Google Colab](https://colab.research.google.com), choose **File > Upload notebook** and pick the file.")
