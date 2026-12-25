import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *

setup()
st.title("Start here: Colab and GitHub")
st.markdown("You need a Google account and a free GitHub account. You do not install anything on your computer.")
t = st.tabs(["1 Work in Colab", "2 Upload your results", "3 If something goes wrong"])
with t[0]:
    st.markdown("""
1. Open the notebook with the button below.
2. Choose **File > Save a copy in Drive** and work in your copy. Otherwise your answers are lost.
3. In the first cell write your country code, for example `LBN`. Run the cell with **Shift + Enter** and allow the access to your Drive.
4. Go from top to bottom. At each `TODO` write the missing step and delete the line that starts with `raise`.
5. Run the next cell. It tells you if your step is right.
""")
    st.link_button("Open notebook 00 in Colab", f"{COLAB}/notebooks/00_country_energy_profile.ipynb", type="primary")
    st.markdown("**Example of a TODO step**")
    a, b = st.columns(2)
    a.caption("Before"); a.code('def capacity_factor(energy_GWh, power_MW):\n    # TODO: watch the units (1 GWh = 1000 MWh)\n    raise NotImplementedError("Write this step first")', language="python")
    b.caption("After (a different function, to show the idea)"); b.code('def full_load_hours(energy_GWh, power_MW):\n    # energy in MWh divided by power in MW gives hours\n    return energy_GWh * 1000 / power_MW', language="python")
    st.markdown("**Country codes**")
    d = latest()[["country", "iso3"]].sort_values("country")
    st.markdown(", ".join(f"{r.country} `{r.iso3}`" for r in d.itertuples()) + ". The United Arab Emirates is the class example.")
with t[1]:
    st.markdown("""
1. Run the last cell of the notebook. You get a zip file, for example `upload_LBN.zip`.
2. Unzip it. You get one folder with your country code.
3. Sign in to GitHub and open the upload page. If GitHub asks you to fork the repository, accept.
4. Drag the **whole folder** into the page and wait until all files are listed.
5. Click **Propose changes**, then **Create pull request**.

A check runs on your files. After your lecturer accepts them, your country appears on the atlas map.
""")
    st.link_button("Open the upload page", f"{GITHUB}/upload/main/countries", type="primary")
    box("The page is public. Do not write your name or student number in any file, and change only your own country folder.", "warn")
with t[2]:
    st.markdown("""
| What you see | What to do |
|---|---|
| `map server busy, next try in ...` | Wait. The notebook tries again by itself. |
| The OpenStreetMap download is not finished | Run the same cell again later. It continues where it stopped. |
| `There is no country ...` | Check the code in the first cell. |
| `NotImplementedError` | A TODO step is still empty. |
| `AssertionError` with a text | Your step gives a wrong value. The text tells you what to check. |
| Red check on GitHub | Open it, read the message, correct and upload again. |
""")
    st.markdown(f"Still a problem? Write to [{MAIL}](mailto:{MAIL}) with a screenshot and your country code.")
