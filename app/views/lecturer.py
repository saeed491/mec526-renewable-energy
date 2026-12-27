import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *
from release import *

setup()
st.title("Lecturer")
if not is_teacher():
    st.markdown("This page is only for the lecturer.")
    with st.form("login"):
        w = st.text_input("Password", type="password")
        if st.form_submit_button("Open", type="primary"):
            time.sleep(1)
            if login(w):
                st.rerun()
            st.error("Wrong password, or no password is set.")
    st.stop()
st.success("You see all sessions in this browser window, also the locked ones. Students see only the open ones.")
if st.button("Leave the lecturer view"):
    st.session_state["teacher"] = False
    st.rerun()
o = open_sessions()
st.dataframe([{"Session": n, "Topic": t, "For students": "open" if n in o else "locked", **{KINDS[k]: len(items(n, k)) for k in KINDS}} for w, n, t, lab in SESSIONS],
             hide_index=True, width="stretch", height=460)
st.subheader("How to open the next session")
st.markdown("""
1. Go to [share.streamlit.io](https://share.streamlit.io), open the menu **⋮** of this app and choose **Settings > Secrets**.
2. Change the line `open_sessions = [1]`, for example to `open_sessions = [1, 2]`. To close a session, take its number out.
3. Click **Save**. The app changes after about one minute.

Some slides of an open session wait for your yes. To show them to students, add a line such as `open_items = ["s01_d3", "s01_d4", "s01_d5"]` (Why is the Earth warm, How to find the best place, From the Sun to your panel).

The line `no_download = ["slides", "videos"]` lists what students can only look at. You can use: `slides`, `videos`, `notes`, `questions`, `notebooks`.
""")
st.caption("View only means that there is no download button. Nobody can stop a student from taking a picture of the screen.")
