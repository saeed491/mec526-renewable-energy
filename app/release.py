"""Course material on the web: which sessions are open, and what can be downloaded.
The material is stored encrypted in app/content. The key and the switches are in the Streamlit secrets of the lecturer."""
import base64, hmac, io, json, pathlib, zipfile

import streamlit as st

CONTENT = pathlib.Path(__file__).resolve().parent / "content"
PLAYLIST = "https://www.youtube.com/playlist?list=PLXgAQTyJcA-4"
KINDS = {"films": "🎓 Lecture films", "videos": "🎬 Short videos", "slides": "🖥️ Slides", "notes": "📖 Notes", "notebooks": "💻 Notebooks", "questions": "✏️ Questions"}


def secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:  # no secrets set yet
        return default


def is_teacher():
    return bool(st.session_state.get("teacher"))


def login(word):
    real = str(secret("lecturer_password", "") or "")
    ok = len(real) >= 8 and hmac.compare_digest(word.encode(), real.encode())
    st.session_state["teacher"] = ok
    return ok


def open_sessions():
    v = secret("open_sessions", [])
    try:
        return {int(x) for x in v}
    except (TypeError, ValueError):
        return set()


def is_open(n):
    return is_teacher() or n in open_sessions()


def may_download(item):
    blocked = secret("no_download", ["slides", "videos"])
    return is_teacher() or not (item["kind"] in blocked or item["id"] in blocked)


@st.cache_data
def catalog(stamp):
    return json.loads((CONTENT / "catalog.json").read_text(encoding="utf-8"))


def item_open(item):
    """Some items of an open session wait for the lecturer's yes ("hold"). Secret open_items = ["id"] opens them."""
    return is_teacher() or not item.get("hold") or item["id"] in (secret("open_items", []) or [])


def items(session, kind=None):
    c = catalog((CONTENT / "catalog.json").stat().st_mtime)
    return [i for i in c if i["session"] == session and kind in (None, i["kind"]) and item_open(i)]


@st.cache_resource(max_entries=24, show_spinner="Opening the file ...")
def _bundle(name, stamp, key):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = (CONTENT / f"{name}.bin").read_bytes()
    data = AESGCM(base64.urlsafe_b64decode(key)).decrypt(raw[:12], raw[12:], name.encode())
    z = zipfile.ZipFile(io.BytesIO(data))
    return {n: z.read(n) for n in z.namelist()}


def bundle(item):
    """Files of one item. Checks the switch again, so a locked item is never opened."""
    if not is_open(item["session"]) or not item_open(item):
        return None
    try:
        p = CONTENT / f"{item['id']}.bin"
        return _bundle(item["id"], p.stat().st_mtime, str(secret("course_key", "")))
    except Exception:
        return None


def locked_note():
    st.info("🔒 This session is not open yet. Your lecturer opens it during the course.")


def viewer(item, files):
    """Shows pages one by one, with buttons and a list of titles."""
    names = sorted(n for n in files if n.endswith(".webp"))
    titles = json.loads(files["titles.json"])
    k = f"pg_{item['id']}"
    st.session_state.setdefault(k, 0)

    def move(d):
        st.session_state[k] = min(len(names) - 1, max(0, st.session_state[k] + d))
    if item["kind"] == "slides":
        parts = {t: i for i, t in enumerate(titles) if len(t) > 4 and t[1:4] == " · "}

        def jump():
            t = st.session_state.get(k + "p")
            if t in parts:
                st.session_state[k] = parts[t]
        st.caption(f"{len(names)} slides. Jump to a part:")
        st.pills("Part", list(parts), key=k + "p", on_change=jump, label_visibility="collapsed")
    a, b, c = st.columns([1, 6, 1], vertical_alignment="bottom")
    a.button("◀ Back", key=k + "a", on_click=move, args=(-1,), width="stretch", disabled=st.session_state[k] == 0)
    c.button("Next ▶", key=k + "c", on_click=move, args=(1,), width="stretch", type="primary", disabled=st.session_state[k] == len(names) - 1)
    b.selectbox("Go to", range(len(names)), key=k, format_func=lambda i: f"{i + 1} / {len(names)}   {titles[i]}", label_visibility="collapsed")
    st.image(files[names[st.session_state[k]]], width="stretch")


def video(item, files):
    v = base64.b64encode(files["video.mp4"]).decode()
    s = base64.b64encode(files["sub.vtt"]).decode()
    stop = "" if may_download(item) else ' controlsList="nodownload" disablePictureInPicture'
    st.html(f'<video controls playsinline preload="metadata"{stop} style="width:100%;border-radius:8px;background:#0c2a31">'
            f'<source src="data:video/mp4;base64,{v}" type="video/mp4">'
            f'<track kind="subtitles" srclang="en" label="English" src="data:text/vtt;base64,{s}"></video>')


def download(item, files):
    if not may_download(item):
        return
    n = next((x for x in ("file.docx", "file.pdf", "nb.ipynb", "video.mp4") if x in files), None)
    if n:
        st.download_button("Download", files[n], file_name=item.get("file") or f"{item['id']}{pathlib.Path(n).suffix}", key=f"dl_{item['id']}", icon="⬇️")
