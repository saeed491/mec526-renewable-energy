"""Helpers for notebook 10: the atlas of the country and the material for the article. MEC 526, Dr. Muhammad Saeed, saeed.aarib@gmail.com
Nothing here writes the article. It collects the results, figures, tables and sources of the student.
"""
import csv
import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio

from . import download as dl

LAYERS = {"solar": ("Solar panels", "01"), "wind": ("Wind", "04"), "hydro": ("Rivers", "06"), "storage": ("Pumped storage", "06"),
          "geothermal": ("Geothermal", "08"), "biomass": ("Biomass", "08"), "hydrogen": ("Hydrogen", "09")}


def load(results, grid):
    """All saved layers. Gives scores (0 to 100, NaN = excluded or outside) and summaries."""
    score, info = {}, {}
    for k in LAYERS:
        p = Path(results) / k
        if not (p / "score.tif").exists():
            continue
        a = rasterio.open(p / "score.tif").read(1)
        if a.shape != (grid.height, grid.width):
            raise ValueError(f"The map '{k}' has another grid. Run its notebook again.")
        score[k] = np.where(a <= 100, a.astype("float32"), np.nan)
        info[k] = json.load(open(p / "summary.json"))
        info[k]["sites"] = json.load(open(p / "sites.geojson"))["features"]
    return score, info


def _MW(t):
    m = re.match(r"\s*([\d.,]+)\s*(kW|MW|GW)", str(t))
    return float(m[1].replace(",", ".")) * {"kW": 1e-3, "MW": 1, "GW": 1e3}[m[2]] if m and m[1].count(".") + m[1].count(",") < 2 else np.nan


def plants(border, data, results):
    """Power plants of OpenStreetMap in the country: source, name, MW (often unknown), place."""
    p = Path(data) / "osm_plants.geojson"
    if not p.exists():
        day = dl._course_copy(Path(data).name, p.name, p)
        if day is None:
            raise RuntimeError("The course file osm_plants.geojson did not load. Run this cell again in one minute.")
        dl.log_source(results, "osm", p.name, day)
    g = gpd.read_file(p)
    g = g[g.within(border.to_crs(4326).union_all())].reset_index(drop=True)
    g["MW"] = [_MW(v) for v in g["output"]]
    g["kind"] = g["source"].fillna("").str.split(";").str[0]
    g.loc[(g.kind == "solar") & g.method.fillna("").str.contains("thermal"), "kind"] = "solar thermal"
    return g


def references(results):
    """One line for each data source that the student has really used."""
    seen = {}
    for r in csv.DictReader(open(Path(results) / "sources.csv", encoding="utf-8")):
        seen.setdefault((r["key"], r["source"]), r)
    return [f"{r['source']}. {r['link']} (licence: {r['licence']}; read on {r['date']})." for r in seen.values()]


GUIDE = [
    ("Title", "One line: what, where, and the main result or method. Not more than 15 words."),
    ("Abstract", "150 to 200 words. Problem, gap, method, main result with a number and its uncertainty, meaning. Write it last."),
    ("1. Introduction", "Why does this country need this answer? What do other studies say (at least 10 of them)? What did nobody do? End with your research question in one sentence."),
    ("2. Data", "Which data, from whom, which year, which cell size? Use the table of sources. What can each data set not see?"),
    ("3. Method", "All equations with units, limits and weights with a reason. Another student must be able to repeat your work with this section only."),
    ("4. Results", "Figures and tables first, then what they show. No opinions here. Every number with a unit and a sensible number of digits."),
    ("5. Test and uncertainty", "The test against real plants, the price study, and one more test of your own. How would the answer change?"),
    ("6. Discussion", "Compare with at least three published values. Explain differences. What are the limits? Who can use the result, and for what not?"),
    ("7. Conclusion", "Three to five sentences. The answer to your question, and one next step."),
    ("Data and code", "The address of your country folder on GitHub, and the notebooks that you used."),
    ("Use of AI tools", "Say which tool you used and for what. You are responsible for every sentence and every reference."),
]


def article_kit(path, country, author, question, figures, tables, refs):
    """Word file with headings, guiding questions, figures, tables and sources. No text for the article."""
    from docx import Document
    from docx.shared import Cm, Pt, RGBColor
    d = Document(); d.styles["Normal"].font.name = "Calibri"; d.styles["Normal"].font.size = Pt(11)
    grey = lambda t: setattr(d.add_paragraph().add_run(t).font.color, "rgb", RGBColor(120, 120, 120))
    d.add_heading(f"Article kit: {country}", 0)
    d.add_paragraph(f"Author: {author}\nResearch question: {question}")
    grey("MEC 526 Renewable Energy, Abu Dhabi University. Dr. Muhammad Saeed, saeed.aarib@gmail.com. The grey text is a guide. Delete it when your own text is ready.")
    for h, g in GUIDE:
        d.add_heading(h, 1); grey(g); d.add_paragraph("")
        for part, title, df in tables:
            if h.startswith(part):
                q = d.add_paragraph(title); q.runs[0].bold = True; q.paragraph_format.keep_with_next = True
                t = d.add_table(rows=1, cols=len(df.columns), style="Light Grid Accent 1")
                for c, n in zip(t.rows[0].cells, df.columns): c.text = str(n)
                for row in df.itertuples(index=False):
                    for c, v in zip(t.add_row().cells, row): c.text = "" if v is None or v != v else str(v)
                for r in t.rows:
                    for c in r.cells:
                        for q in c.paragraphs:
                            for u in q.runs: u.font.size = Pt(8.5)
                d.add_paragraph("")
        for part, f, title in figures:
            if h.startswith(part):
                d.add_picture(str(f), width=Cm(15.5)); d.add_paragraph(title)
    d.add_heading("Sources of the data", 1)
    for i, r in enumerate(refs): d.add_paragraph(f"[{i + 1}] {r}")
    d.save(path)
