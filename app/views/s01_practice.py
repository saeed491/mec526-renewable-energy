import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common import *

setup()
st.title("Session 1 · Practice and quiz")
st.caption("Every problem gets new numbers. Solve it on paper first. An answer within 1 % is correct.")


def cf(r):
    P, h = r.choice([20, 50, 60, 100, 150, 200, 400]), r.choice([1600, 1750, 1900, 2100, 2600, 3000, 3500]); E = P * h / 1000
    return dict(text=f"A plant has a power of <b>{P} MW</b> and makes <b>{E:g} GWh</b> in one year. Find its capacity factor in <b>%</b>.", answer=100 * h / 8760, unit="%",
                hint="Compare with the energy at full power for 8760 hours. 1 GWh = 1000 MWh.", solution=f"Full power: {P} × 8760 = {P*8760:,} MWh. CF = {E*1000:,.0f} / {P*8760:,} = **{100*h/8760:.1f} %**")


def pv(r):
    A, q, y = r.choice([500, 1200, 2500, 4000]), r.choice([120, 150, 200, 250]), r.choice([1450, 1600, 1750, 1850]); P = A * q / y
    return dict(text=f"A building has <b>{A} m²</b> of floor and uses <b>{q} kWh per m² and year</b>. PV gives <b>{y} kWh per kW</b> and year. Which PV power in <b>kW</b> makes the same yearly energy?", answer=P, unit="kW",
                hint="Find the yearly demand in kWh first, then divide by the yield.", solution=f"Demand = {A} × {q} = {A*q:,} kWh. P = {A*q:,} / {y} = **{P:.1f} kW**")


def chain(r):
    e, g, c = r.choice([0.38, 0.45, 0.52, 0.58]), r.choice([0.88, 0.92, 0.95]), r.choice([2.8, 3.2, 4.0, 4.5]); q = r.choice([5, 10, 20, 50]); x = q / (e * g * c)
    return dict(text=f"A room needs <b>{q} kWh of cooling</b>. The air conditioner has a COP of <b>{c}</b>, <b>{g*100:.0f} %</b> of the electricity arrives, and the gas plant is <b>{e*100:.0f} %</b> efficient. How much gas energy is burned, in <b>kWh</b>?", answer=x, unit="kWh",
                hint="Go from right to left: cooling, electricity at the building, plant output, gas.", solution=f"{q} / ({c} × {g} × {e}) = **{x:.2f} kWh**")


def force(r):
    a, b = r.choice([278, 300, 350]), r.choice([400, 450, 500, 600, 700]); f = forcing(b, a)
    return dict(text=f"CO₂ rises from <b>{a} ppm</b> to <b>{b} ppm</b>. Find the radiative forcing in <b>W/m²</b>.", answer=f, unit="W/m²", hint="ΔF = 5.35 ln(C/C₀). Use the natural logarithm.", solution=f"ΔF = 5.35 × ln({b}/{a}) = 5.35 × {f/5.35:.3f} = **{f:.2f} W/m²**")


def avoid(r):
    E, o, n = r.choice([20, 45, 120, 300]), r.choice([146, 390, 468, 530, 632]), r.choice([12, 30, 50]); x = E * (o - n) / 1000
    return dict(text=f"A new plant makes <b>{E} GWh</b> per year and causes <b>{n} g per kWh</b> over its life. It replaces electricity with <b>{o} g per kWh</b>. How much CO₂ does it avoid each year, in <b>thousand tonnes</b>?", answer=x, unit="thousand t",
                hint="1 GWh = 10⁶ kWh and 1 t = 10⁶ g, so 1 g per kWh is 1 t per GWh.", solution=f"({o} − {n}) t per GWh × {E} GWh = {E*(o-n):,} t = **{x:.2f} thousand t**")


def land(r):
    E, y, h = r.choice([5, 10, 24, 38, 58]), r.choice([1350, 1500, 1650, 1800]), r.choice([1.0, 1.2, 1.5, 2.0]); P = E * 1e6 / y; L = P * h / 100
    return dict(text=f"A country uses <b>{E} TWh</b> per year. PV gives <b>{y} kWh per kW</b> and needs <b>{h} hectares per MW</b>. Which land area in <b>km²</b> makes the same energy with PV?", answer=L, unit="km²",
                hint="Power first. 1 TWh = 10⁹ kWh, and 100 hectares = 1 km².", solution=f"P = {E} × 10⁹ / {y} = {P*1000:,.0f} kW = {P:,.0f} MW. Land = {P:,.0f} × {h} / 100 = **{L:.1f} km²**")


def sc(r):
    v = dict(zip(LIMITS, (r.choice([1300, 1450, 1600, 1750, 1850]), r.choice([2, 4, 5, 7]), r.choice([5, 12, 20, 33]), r.choice([3, 6, 10, 15])))); m, x = score(v)
    k = list(LIMITS)
    return dict(text=f"A place has a PV output of <b>{v[k[0]]} kWh per kW</b>, a slope of <b>{v[k[1]]}°</b>, <b>{v[k[2]]} km</b> to the grid and <b>{v[k[3]]} km</b> to a road. Marks: PV output 0 at 1000 and 1 at 1900; slope 0 at 10° and 1 at 1°; grid 0 at 40 km and 1 at 2 km; road 0 at 20 km and 1 at 1 km. Weights: 0.50, 0.15, 0.25, 0.10. Find the <b>score from 0 to 100</b>.", answer=x, unit="points",
                hint="Mark = (x − zero) / (one − zero). Then add mark × weight and multiply by 100.", solution="Marks: " + ", ".join(f"{m[i]:.3f}" for i in k) + ". Score = 100 × (" + " + ".join(f"{WEIGHTS[i]:.2f} × {m[i]:.3f}" for i in k) + f") = **{x:.1f}**")


BANK = {"Capacity factor": cf, "PV for a building": pv, "From fuel to cooling": chain, "CO₂ forcing": force, "CO₂ avoided": avoid, "Land for PV": land, "Score of a place": sc}
practice_page(BANK, "S01")
