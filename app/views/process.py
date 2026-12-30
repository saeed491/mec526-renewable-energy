import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import base64
from common import *
from release import *
import plotly.graph_objects as go

setup()
st.markdown("<style>[data-testid=stMetricValue] {font-size: 1.3rem;} [data-testid=stMetricValue] *, [data-testid=stMetricLabel] * {white-space: normal !important; overflow: visible !important; text-overflow: clip !important;}</style>", unsafe_allow_html=True)
st.title("UAE: the whole process")
st.markdown("One country, one line of work: from the first number to the energy plan. This is the class example. You do the same steps for your own country.")
# name of the step, session that opens it, notebooks, page of the app
STEPS = [("The country", 1, ["00_country_energy_profile", "00b_data_download"], ("countries", "Country data")), ("Solar map", 2, ["01_solar_map"], ("uae", "UAE energy sites")),
         ("Solar tower", 3, ["02_solar_tower"], None), ("CO₂ cycle", 4, ["03_sco2_cycle"], ("designer", "Plant designer")), ("Wind map", 6, ["04_wind_map"], ("uae", "UAE energy sites")),
         ("Wind turbine", 6, ["05_wind_turbine"], ("turbine", "Wind turbine designer")), ("Water and storage", 8, ["06_water_map", "07_water_turbine"], ("hydro", "Water turbine designer")),
         ("Heat and hydrogen", 10, ["08_geothermal_biomass", "09_battery_hydrogen"], None), ("Atlas and plan", 11, ["10_country_atlas_article"], ("atlas", "Atlas map"))]
if not is_open(1):
    locked_note(); st.stop()
files = bundle({"id": "s01_process", "session": 1})
if files is None:
    st.error("The example cannot be opened. Please tell your lecturer."); st.stop()
D = json.loads(files["process.json"])
S = st.session_state
S.setdefault("pr_step", 0)
sp = lambda x, n=0: f"{x:,.{n}f}".replace(",", " ")
T, C, W_, A, PR = D["tower"], D["cycle"], D["turbine"], D["atlas"], D["profile"]
SHORT = [f"{PR['generation_TWh']:.0f} TWh a year", f"{D['solar']['sites'][0]['PVOUT_kWh_per_kW']:,.0f} kWh/kW".replace(",", " "), f"{T['GWh_year']:.0f} GWh a year", f"{C['table'][1]['efficiency']:.0%}".replace("%", " %"), f"{D['wind']['sites'][0]['speed_m_s']:.1f} m/s",
         f"{W_['best']['LCOE']:.0f} USD/MWh", f"{D['storage']['sites'][0]['head_m']:.0f} m height", f"{D['hydrogen']['sites'][0]['USD_kg']:.1f} USD/kg", f"{A['plan']['sun_GW']:.0f} + {A['plan']['wind_GW']:.0f} GW"]


def go_to(i):
    S["pr_step"] = min(len(STEPS) - 1, max(0, i))


# ---------------------------------------------------------------- the chain
h = ""
for i, (n, s, *_r) in enumerate(STEPS):
    on, now = is_open(s), i == S["pr_step"]
    h += (f'<div style="flex:1 1 95px;min-width:95px;border-radius:8px;padding:8px 9px;background:{TEAL if now else "#EAF1F2" if on else "#F3F3F3"};color:{"white" if now else INK if on else "#8A979B"}">'
          f'<div style="font-size:.74rem;opacity:.8">Step {i + 1}</div><div style="font-weight:600;font-size:.86rem;line-height:1.15">{n}</div>'
          f'<div style="font-size:.76rem;margin-top:4px">{SHORT[i] if on else "🔒 session " + str(s)}</div></div>')
st.html(f'<div style="display:flex;flex-wrap:wrap;gap:6px">{h}</div>')
a, b, c = st.columns([1, 5, 1], vertical_alignment="bottom")
i = S["pr_step"]
a.button("◀ Back", on_click=go_to, args=(i - 1,), disabled=i == 0, width="stretch", key="pr_b")
c.button("Next ▶", on_click=go_to, args=(i + 1,), disabled=i == len(STEPS) - 1, width="stretch", type="primary", key="pr_n")
b.selectbox("Step", range(len(STEPS)), key="pr_step", format_func=lambda k: f"Step {k + 1} of {len(STEPS)}: {STEPS[k][0]}", label_visibility="collapsed")
name, ses, books, page = STEPS[i]
if not is_open(ses):
    st.info(f"🔒 This step opens with session {ses}. Do your own country first, then compare.")
    st.stop()


# ---------------------------------------------------------------- drawing
def amap(k, label, text, extra=()):
    (s, w), (n, e) = D[k]["bounds"]
    P = D[k]["sites"]
    f = go.Figure()
    f.add_scattermap(lon=[p["lon"] for p in P], lat=[p["lat"] for p in P], text=[f"<b>Place {j + 1}</b>, score {p['score']:.0f}<br>{text(p)}" for j, p in enumerate(P)], hovertemplate="%{text}<extra></extra>", mode="markers", marker=dict(size=15, color=ORANGE), name="five best places")
    for (lat, lon, t, col) in extra:
        f.add_scattermap(lon=[lon], lat=[lat], mode="markers", marker=dict(size=17, color=col), name=t, hovertemplate=t + "<extra></extra>")
    lay = []
    if k + ".png" in files:
        lay = [dict(sourcetype="image", source="data:image/png;base64," + base64.b64encode(files[k + ".png"]).decode(), coordinates=[[w, n], [e, n], [e, s], [w, s]], opacity=0.8, below="traces")]
    f.update_layout(map=dict(style="carto-voyager", center=dict(lon=53.95, lat=24.3), zoom=6.0, layers=lay), height=470, margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation="h", y=-0.02))
    st.plotly_chart(f, width="stretch", key=f"pr_map_{k}")
    st.caption(label + " Lines and places: © OpenStreetMap contributors, ODbL. Background: CARTO.")


def out(rows):
    q = st.columns(2)
    for j, (k, v, *t) in enumerate(rows):
        q[j % 2].metric(k, v, help=t[0] if t else None)


def flow(come, do, go_):
    st.markdown(f"**What comes in:** {come}  \n**What we do:** {do}  \n**What goes on:** {go_}")


YE = "Yellow land has a high score, dark blue land a low one, grey land is excluded."
st.subheader(f"Step {i + 1}: {name}")
L, R = st.columns([1.55, 1], gap="large")
if i == 0:
    with L:
        q = {k: v for k, v in PR["shares_percent"].items() if v > 0}
        q = dict(sorted(q.items(), key=lambda t: t[1]))
        f = go.Figure(go.Bar(x=list(q.values()), y=list(q), orientation="h", marker_color=[SOURCES[k] for k in q], text=[f"{v:.1f} %" for v in q.values()], textposition="outside"))
        f.update_xaxes(title="share of the electricity, %", range=[0, 80]); chart(f, 400)
        st.caption(f"Electricity of the UAE in {PR['year']}. {PR['source']}, CC BY 4.0.")
    with R:
        out([("Electricity in one year", f"{PR['generation_TWh']:.0f} TWh"), ("CO₂ for each kWh", f"{PR['carbon_intensity_g_per_kWh']:.0f} g"), ("Panels for all of it", f"{PR['pv_for_all_electricity_GW']:.0f} GW", "The energy of one year only. Night and day are not looked at yet."), ("Land for these panels", f"{PR['pv_land_percent']:.1f} % of the country")])
        flow("the energy statistics of the country.", "we ask how large the task is, and we load all maps: sun, wind, land, height, roads and power lines.", "maps with cells of 500 m. There is enough land. So the question is not **if**, but **where**.")
elif i == 1:
    with L:
        amap("solar", "Solar score, 0 to 100. " + YE, lambda p: f"{p['PVOUT_kWh_per_kW']:.0f} kWh/kW, {p['grid_km']:.1f} km to a power line")
    with R:
        d = D["solar"]
        out([("Excluded land", f"{d['excluded_percent']:.0f} %"), ("Score 70 or more", f"{sp(d['high_km2'])} km²"), ("Best place", f"{d['sites'][0]['lat']:.2f} N, {d['sites'][0]['lon']:.2f} E"), ("Energy there", f"{sp(d['sites'][0]['PVOUT_kWh_per_kW'])} kWh/kW")])
        flow("sunlight, slope, distance to the power line and to the road.", "we take out the land that cannot be used. The rest gets a score: sun 50 %, power line 25 %, slope 15 %, road 10 %.", "five places. Their scores are " + f"{d['sites'][4]['score']:.1f} to {d['sites'][0]['score']:.1f}" + ", so they are equal. In the UAE the power line decides, not the sun.")
elif i == 2:
    M = D["tower_map"]
    with L:
        v = st.segmented_control("Picture", ["Two days of the plant", "All designs"], default="Two days of the plant", key="pr_tw", label_visibility="collapsed")
        if v == "All designs":
            f = go.Figure(go.Heatmap(x=[f"{x} h" for x in M["h"]], y=[str(y) for y in M["sm"]], z=M["lcoe"], text=[[f"{z:.0f}" for z in q] for q in M["lcoe"]], texttemplate="%{text}", colorscale="Viridis_r", zmin=110, zmax=200, colorbar=dict(title="USD/MWh")))
            f.update_xaxes(title="storage: hours at full power"); f.update_yaxes(title="solar multiple", type="category"); chart(f, 430)
            st.caption("Cost of the electricity. A solar multiple of 2.4 means: at noon the mirrors give 2.4 times the heat that the engine needs. The rest goes to the salt tank.")
        else:
            m = st.radio("Month", list(D["tower_day"]), horizontal=True, key="pr_mo", label_visibility="collapsed")
            q = D["tower_day"][m]; x = list(range(48))
            f = go.Figure()
            f.add_scatter(x=x, y=q["heat"], name="heat from the receiver, MW", line=dict(color=ORANGE, width=3), fill="tozeroy", fillcolor="rgba(217,130,43,.18)")
            f.add_scatter(x=x, y=q["elec"], name="electricity, MW", line=dict(color=TEAL, width=3, shape="hv"))
            f.add_scatter(x=x, y=q["tank"], name="salt tank, % full", line=dict(color="#8E6BBF", width=2, dash="dot"))
            f.update_xaxes(title="hours, local time (two days)", tickvals=list(range(0, 49, 6)), ticktext=[str(t % 24) for t in range(0, 49, 6)]); f.update_yaxes(title="MW or %"); chart(f, 430)
            st.caption("50 MW, solar multiple 2.4, tank for 10 hours. Weather of 2023 from NASA POWER, scaled to the sunlight of the Global Solar Atlas.")
    with R:
        o = T["optimum"]
        out([("Place", f"{T['lat']:.2f} N, {T['lon']:.2f} E", "Near the solar plant Shams 1"), ("Direct sunlight", f"{sp(T['DNI_map_kWh_m2'])} kWh/m² a year"), ("Mirrors of 100 m²", sp(T["heliostats"])), ("Salt", f"{sp(T['salt_t'])} t"), ("Electricity", f"{T['GWh_year']:.0f} GWh a year"), ("Cheapest design", f"{o['LCOE']:.0f} USD/MWh", f"solar multiple {o['SM']}, {o['storage_h']:.0f} h, {sp(o['heliostats'])} mirrors, {o['invest_MUSD']:.0f} million USD")])
        flow("one place with much direct sunlight, power line and road.", "we size the mirrors, the receiver and the tank, and we run the plant for each hour of one year.", "hot salt of 565 °C, day and night. The larger tank is cheaper for each MWh, because the engine works for more hours.")
        st.caption("The example study of session 6 uses another place, near Sweihan. So its numbers are a little different.")
elif i == 3:
    with L:
        f = go.Figure()
        for k, col in (("simple", ORANGE), ("recompression", TEAL)):
            f.add_scatter(x=D["cyc_T"], y=D["cyc"][k], name=k, mode="lines+markers", line=dict(color=col, width=3))
        f.add_vline(x=C["T1_C"], line=dict(color=GREY, dash="dot")); f.update_xaxes(title="CO₂ at the compressor inlet, °C"); f.update_yaxes(title="efficiency, %"); chart(f, 430)
        st.caption(f"Best low pressure and best split at each temperature. Turbine inlet {C['T_turbine_C']} °C. Dotted line: the class design, {C['T1_C']} °C for a hot country with dry cooling.")
    with R:
        s, r = C["table"]
        st.dataframe([{"At 45 °C": k, "Simple": x, "Recompression": y} for k, x, y in (("Efficiency", f"{100 * s['efficiency']:.1f} %", f"{100 * r['efficiency']:.1f} %"), ("Mirrors", sp(s["heliostats"]), sp(r["heliostats"])), ("Salt, t", sp(s["salt, t"]), sp(r["salt, t"])), ("CO₂ flow, kg/s", str(s["CO2 flow, kg/s"]), str(r["CO2 flow, kg/s"])), ("Heat in the recuperators, MW", str(s["recuperator, MW"]), str(r["recuperator, MW"])))], hide_index=True, width="stretch")
        flow("hot salt from the tower, and the hot air of the UAE.", "we compare two CO₂ cycles with the same rules.", f"the power block. The better cycle needs {s['heliostats'] - r['heliostats']} mirrors fewer, but {sp(r['salt, t'] - s['salt, t'])} t more salt, because the salt comes back warmer. There is no free win.")
elif i == 4:
    with L:
        amap("wind", "Wind score, 0 to 100. " + YE, lambda p: f"{p['speed_m_s']:.1f} m/s, {p['grid_km']:.1f} km to a power line")
    with R:
        d = D["wind"]
        out([("Excluded land", f"{d['excluded_percent']:.0f} %"), ("Score 70 or more", f"{sp(d['high_km2'])} km²"), ("Mean wind at 100 m", f"{d['mean_speed']:.1f} m/s"), ("At the best place", f"{d['sites'][0]['speed_m_s']:.1f} m/s")])
        flow("the wind map, the same land and the same power lines.", "the same method as for the sun, with other weights: energy 55 %, power line 25 %, slope 10 %, road 10 %. And at least 1 km to homes.", "a place in the far west, near Al Sila. A real wind farm stands some kilometers away. The method did not know this. A good sign, but one place is not a proof.")
elif i == 5:
    M = D["turb_map"]
    with L:
        f = go.Figure()
        for H, q, col in zip(M["H"], M["lcoe"], ("#B9CED2", "#8FB6BC", "#5F9AA2", TEAL, ORANGE, "#8E6BBF")):
            f.add_scatter(x=M["sp"], y=q, name=f"tower {H} m", mode="lines+markers", line=dict(color=col, width=3 if H == W_["best"]["hub"] else 1.8))
        f.update_xaxes(title="power for each m² of the rotor, W/m² (left: large rotor)"); f.update_yaxes(title="USD/MWh"); chart(f, 430)
        st.caption("Generator of 4 500 kW. Interest 7 %, 25 years, prices of the USA in 2023. The rotor must stay 30 m above the ground.")
    with R:
        x, y = W_["first_idea"], W_["best"]
        st.dataframe([{"": k, "First idea": u, "Best design": v} for k, u, v in (("Rotor", f"{x['D']:.0f} m", f"{y['D']:.0f} m"), ("Tower", f"{x['hub']:.0f} m", f"{y['hub']:.0f} m"), ("Energy of one turbine", f"{sp(x['MWh'])} MWh", f"{sp(y['MWh'])} MWh"), ("Capacity factor", f"{x['cf']:.2f}", f"{y['cf']:.2f}"), ("Investment, million USD", f"{x['invest'] / 1e6:.1f}", f"{y['invest'] / 1e6:.1f}"), ("Cost, USD/MWh", f"{x['LCOE']:.0f}", f"{y['LCOE']:.0f}"))], hide_index=True, width="stretch")
        flow(f"the wind of a place near Al Sila ({W_['lat']:.2f} N, {W_['lon']:.2f} E): {W_['speed_100_m_s']} m/s, k = {W_['weibull_k']}.", "we calculate all rotors and towers for one generator.", "a turbine with a large rotor, because the wind is low. The lines are flat near the best point, so a smaller blade costs almost nothing.")
elif i == 6:
    with L:
        amap("storage", "Best places for two lakes (orange), first screening.", lambda p: f"height between the lakes {p['head_m']:.0f} m", [(p["lat"], p["lon"], f"best river piece {j + 1}: {p['power_MW'] * 1000:.0f} kW", "#1D5C8F") for j, p in enumerate(D["hydro"]["sites"][:2])])
    with R:
        s = D["water"]; hd = D["storage"]["sites"][0]["head_m"]
        out([("All rivers together", f"{D['hydro']['usable_MW_at_mean_flow']:.1f} MW", "At the mean flow, pieces that pass the limits of the class"), ("Best height for two lakes", f"{hd:.0f} m"), ("Water for 250 MW, 6 h", f"{s['water_million_m3'] * s['height_m'] / hd:.1f} million m³", f"The class value for {s['height_m']} m is {s['water_million_m3']:.1f} million m³. More height needs less water."), ("Comes back", f"{100 * s['round_trip']:.0f} %")])
        flow("the elevation map and a river model.", "we look for water that falls, and for two flat places with a large height between them.", "an honest answer: the UAE has almost no river power. But the mountains can store solar power for the evening. Hatta does this with 250 MW (DEWA).")
        st.caption("Rivers in the UAE carry water only after rain. The model gives a mean over many years.")
elif i == 7:
    with L:
        k = st.segmented_control("Layer", ["Hydrogen", "Heat of the Earth"], default="Hydrogen", key="pr_own", label_visibility="collapsed")
        if k == "Heat of the Earth":
            amap("geothermal", "Geothermal score, 0 to 100. " + YE, lambda p: f"{p['temp_3km_C']:.0f} °C at 3 km depth")
        else:
            amap("hydrogen", "Hydrogen score, 0 to 100. " + YE, lambda p: f"{p['USD_kg']:.2f} USD/kg, {p['sea_km']:.0f} km to the sea")
    with R:
        g, y = D["geothermal"], D["hydrogen"]
        t = next(q for q in D["steady"] if q["served"] == "0.95" and q["plant"] == "sun and wind")
        out([("Rock at 3 km depth", f"{g['temp_3km_C'][1]:.0f} °C"), ("Heat measurements in the UAE", str(g["points_in_country"]), "In the open data base of the class"), ("Hydrogen, best place", f"{y['sites'][0]['USD_kg']:.1f} USD/kg", "World price of the electrolyser"), ("Steady power, 95 %", f"{float(t['USD_MWh']):.0f} USD/MWh", f"{t['pv_kW']} kW of panels, {t['wind_kW']} kW of wind and {t['battery_kWh']} kWh of battery for 1 kW of steady power")])
        flow("the best sun and wind of steps 2 and 5.", "each student adds one layer. We show two: heat from the Earth, and hydrogen from sun and wind.", "for the UAE the heat is low and not measured in our data, so its map stays uncertain. Hydrogen is possible near the coast, but it is not cheap.")
else:
    v = L.segmented_control("Picture", ["Atlas", "Test", "Sun or wind", "How sure", "Plan"], default="Atlas", key="pr_at", label_visibility="collapsed") or "Atlas"
    with L:
        st.image(files[{"Atlas": "atlas", "Test": "test", "Sun or wind": "sunwind", "How sure": "sure", "Plan": "plan"}[v] + ".webp"], width="stretch")
        st.caption({"Atlas": "All layers of one country on one page.", "Test": f"Real solar plants stand on better land than {A['test'][0]['Mean rank']:.0f} % of the country (mean of {A['test'][0]['Places']} places). By luck it would be 35 to 65 %. For wind there is no plant in the data, so the wind map is not tested.",
                    "Sun or wind": f"By the score the sun wins everywhere. By the cost, wind is cheaper on {A['wind_by_cost_percent']:.0f} % of the land. The two maps answer two different questions.", "How sure": f"1 000 cases with other prices: on {A['safe_sun_percent']:.0f} % of the land the sun always wins, on {A['open_percent']:.0f} % the answer is open.",
                    "Plan": "Left: how much of the demand sun and wind serve at once. Right: the cheapest plan for each share."}[v])
    with R:
        p = A["plan"]
        out([("Solar panels", f"{p['sun_GW']:.0f} GW"), ("Wind", f"{p['wind_GW']:.0f} GW"), ("Batteries", f"{p['battery_GWh']:.0f} GWh"), ("Share of the demand", f"{p['served_percent']:.0f} %"), ("Cost", f"{p['USD_MWh']:.0f} USD/MWh"), ("Investment", f"{p['investment_billion_USD']:.0f} billion USD")])
        flow("all maps and all costs.", "we test the maps with real plants, compare costs, and ask how sure we are.", "one plan, one question and one article.")
        st.caption(f"Teaching plan for a mean demand of {A['mean_demand_GW']:.1f} GW with the weather of one place and one year. It is not a forecast for the UAE.")
        box(f"<b>From here to the article.</b> Question: {A['question']}<br>Weak point: {A['weak_point']}")

st.markdown("---")
q = st.columns([2, 1])
q[0].markdown("**Do it for your country:** " + " · ".join(f"notebook {n[:3].strip('_')}" for n in books) + f", in session {ses}.")
if page and is_open({"designer": 4, "turbine": 6, "hydro": 8, "uae": 2}.get(page[0], 1)):
    q[1].page_link(f"views/{page[0]}.py", label=f"Open: {page[1]}", icon="➡️")
box("All results are a first screening with simple models. They are not validated, and land with a high score is not the same as land that is available. The page <i>UAE energy sites</i> uses another map with more layers, so its scores and places are different.", "warn")
with st.expander("Data and sources"):
    st.markdown("""
- **Results:** class run of the course notebooks 00 to 10 for the UAE, December 2026, cells of 500 m. Dr. Muhammad Saeed.
- **Sun:** [Global Solar Atlas](https://globalsolaratlas.info), World Bank Group and Solargis, CC BY 4.0; hours of 2023 from [NASA POWER](https://power.larc.nasa.gov).
- **Wind:** [Global Wind Atlas](https://globalwindatlas.info), DTU, CC BY 4.0. **Rivers:** [GloFAS v4](https://global-flood.emergency.copernicus.eu), Copernicus.
- **Height and land:** Copernicus DEM, ESA WorldCover 2021. **Lines, roads, plants:** © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
- **Electricity:** [Our World in Data](https://ourworldindata.org/energy), CC BY 4.0. **Hatta:** [DEWA](https://www.dewa.gov.ae).
""")
