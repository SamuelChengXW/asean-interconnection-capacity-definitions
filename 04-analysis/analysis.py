"""Reproduce every table, figure and headline number of the paper.

Run from anywhere:  python analysis.py
Inputs:  ../03-data/raw/*.csv   Outputs: output/, ../figures/
"""
import csv
import itertools
import json
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT, FIG = ROOT / "03-data" / "raw", Path(__file__).resolve().parent / "output", ROOT / "figures"
if not RAW.is_dir():  # flat copy: CSVs next to the script
    ROOT = RAW = Path(__file__).resolve().parent
    OUT, FIG = ROOT / "output", ROOT / "figures"
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)


def read(name):
    with open(RAW / name, newline="") as f:
        return list(csv.DictReader(f))


def mw(row, key):
    return float(row[key]) if row[key] else 0.0


projects = read("apg_aims3_projects.csv")
aims = read("aims3_2020_existing.csv")
totals = {r["key"]: float(r["total_mw"]) for r in read("published_totals.csv")}
# Renewable capacity: IRENA. Fossil and nuclear capacity and net imports: Ember. (Ember's renewable
# capacity omits most geothermal and understates Singapore's bioenergy, so it is not used.)
em = {(r["member_state"], r["year"]): r for r in read("ember_2020_2024.csv")}
# Off-grid plant cannot use a cross-border line, so IRENA's off-grid capacity is taken out.
offgrid = {(r["member_state"], r["year"]): r for r in read("irena_offgrid_2020_2024.csv")}
ember, ember20, netimp = {}, {}, {}
for r in read("irena_2020_2024.csv"):
    m, y = r["member_state"], r["year"]
    off = offgrid[m, y]
    ren = float(r["renewables_mw"]) - float(off["offgrid_renewables_mw"])
    other = (float(em[m, y]["total_gw"]) - float(em[m, y]["renewables_gw"])) * 1000
    v = dict(total=other + ren, renewables=ren, 
             solar_wind=float(r["solar_mw"]) - float(off["offgrid_solar_mw"]) + float(r["wind_mw"]))
    if y == "2024":
        ember[m], netimp[m] = v, float(em[m, y]["net_imports_twh"])
    else:
        ember20[m] = v
HOURS = 8784  # 2024 was a leap year
arrangement = read("link_arrangements.csv")
grids = read("malaysia_grids_official.csv")
req25 = read("aims3_2025_re_target.csv")
aims2040 = {r["no"]: float(r["aims3_re_target_2040_mw"]) for r in read("aims3_2040_re_target.csv")}

STATE = {"Peninsular Malaysia": "Malaysia", "Sarawak": "Malaysia", "Sabah": "Malaysia",
         "West Kalimantan": "Indonesia", "North Kalimantan": "Indonesia", "Sumatera": "Indonesia",
         "Kalimantan": "Indonesia", "Java": "Indonesia", "Singapore": "Singapore",
         "Thailand": "Thailand", "Lao PDR": "Lao PDR", "Vietnam": "Vietnam", "Cambodia": "Cambodia",
         "Myanmar": "Myanmar", "Brunei": "Brunei", "Philippines": "Philippines"}
SG, TH, TL, LV = ("Peninsular Malaysia - Singapore", "Thailand - Peninsular Malaysia",
                  "Thailand - Lao PDR", "Lao PDR - Vietnam")
LC = "Lao PDR - Cambodia"


def links(rows, key):
    return {r["connection"]: mw(r, key) for r in rows if mw(r, key)}


def by_state(lk):
    out = {}
    for name, v in lk.items():
        for end in name.split(" - "):
            out[STATE[end]] = out.get(STATE[end], 0.0) + v
    return out


def malaysia(lk):
    return by_state(lk)["Malaysia"]


base = links(projects, "existing_mw")                     # ACE 2024, grid-to-grid
upgraded = dict(base)
upgraded[SG] = base[SG] + mw(projects[0], "ongoing_to_2024_mw_low")
sg1000 = {**base, SG: 1000.0}                             # EMA / ACE Updates 2025 figure
status2020 = links(aims, "existing_2020_mw")              # AIMS III Table 3-16
T24, T20 = sum(base.values()), sum(status2020.values())
assert T24 == totals["profiles_table"] == 2870
assert T20 == totals["aims3_status"] == 7650


def share(lk):
    return 100 * malaysia(lk) / sum(lk.values())


B = share(base)
exchange = {r["connection"]: mw(r, "energy_exchange_mw") for r in arrangement if mw(r, "energy_exchange_mw")}
for r in arrangement:
    assert mw(r, "energy_exchange_mw") + mw(r, "power_purchase_mw") == base[r["connection"]]
assert set(base) == {r["connection"] for r in arrangement}

# ------------------------------------------------ 1. progress against the AIMS III RE target scenario, 2025
INTERNAL = {"3", "8b", "18a", "18b"}                      # links inside one member state
cross = [r for r in req25 if r["no"] not in INTERNAL]
required = sum(mw(r, "mw") for r in cross)
assert sum(mw(r, "mw") for r in req25) == 20284 and required == 12112
lao_borders = sum(mw(r, "mw") for r in cross if r["no"] in ("9", "10"))
L24 = base[TL] + base.get(LV, 0)                          # grid-to-grid existing on the two Lao borders
restated = required - lao_borders + L24                   # scenario with those borders held at today's grid-to-grid
lc_req = sum(mw(r, "mw") for r in cross if r["no"] == "13")
L20 = status2020[TL] + status2020[LV]
mm_req = sum(mw(r, "mw") for r in cross if r["no"] == "11")
opt = {r["no"]: mw(r, "mw") for r in read("aims3_2025_optimum.csv")}
assert sum(opt.values()) == 15227                         # printed as 15,226 (rounding)
opt_req = sum(v for k, v in opt.items() if k not in INTERNAL and k not in ("9", "10"))
M_E, M_R = T24 - L24, required - lao_borders              # matched borders
SGX = 1000.0 - base[SG]
# every combination of the open choices: Singapore rating, Vietnam-Cambodia value, two uncertain borders, planning case, Lao borders
VC = "Vietnam - Cambodia"
VCX = 400 - base[VC]                                      # 400 MW on the map labels (TransitionZero), 200 MW in the table
SGS = (0, SGX, 1050.0 - base[SG])
combos = []
for case, sc in (("RE Target", {r["no"]: mw(r, "mw") for r in req25}), ("Optimum", opt)):
    for sgx, vcx, no_lc_, no_mm, held_ in itertools.product(SGS, (0, VCX), (0, 1), (0, 1), (0, 1)):
        r_ = sum(v for k, v in sc.items() if k not in INTERNAL and k not in ("9", "10"))
        e_ = M_E + sgx + vcx + held_ * L24 - no_lc_ * base[LC]
        r_ += held_ * L24 - no_lc_ * sc["13"] - no_mm * sc["11"]
        combos.append(dict(case=case, sg=sgx, vc=vcx, no_lc=no_lc_, no_mm=no_mm, held=held_, pct=100 * e_ / r_))
over_half = [c for c in combos if c["pct"] >= 50]
# the masterplan's third case, the national development plans as they stood
pdp = {r["no"]: mw(r, "mw") for r in read("aims3_2025_base.csv")}
assert sum(pdp.values()) == 8735
pdp_req = sum(v for k, v in pdp.items() if k not in INTERNAL and k not in ("9", "10"))
# ACE's 2024 figure for the masterplan requirement (15,246 MW), less the scenario's domestic links
later_req = 15246 - (sum(mw(r, "mw") for r in req25) - required)
# the 2040 column of ACE's 2024 table, which enters grid-to-grid values on the two Lao borders
ace2040 = sum(mw(r, "aims3_2040_mw") for r in projects if r["no"] not in INTERNAL)
# name, existing (Singapore at 525), scenario, comparison, whether the Singapore upgrade applies
INF = "Category inferred"
progress = [
    ("Renewable scenario, two Lao PDR borders left out", M_E, M_R, INF, True),
    ("Same, two Lao PDR borders kept at present grid-to-grid", T24, restated, INF, True),
    ("First case, Lao PDR-Cambodia also left out ", M_E - base[LC], M_R - lc_req, INF, True),
    ("First case, Thailand-Myanmar also left out", M_E, M_R - mm_req, INF, True),
    ("Second case, Thailand-Myanmar left out, Vietnam-Cambodia at 400 MW ", T24 + VCX, restated - mm_req, INF, True),
    ("Optimum Case, two Lao PDR borders left out", M_E, opt_req, INF, True),
    ("Base Case, two Lao PDR borders left out", M_E, pdp_req, INF, True),
    ("ACE's own 2040 column, all cross-border links", T24, ace2040, "Category inferred", True),
    ("2020 table, two Lao PDR borders left out", T20 - L20, M_R, INF, False),
    ("2020 table as published, all borders", T20, required, "Mainly export plants", False),
    ("2024 table, all borders", T24, required, "Mismatched", True),
    ("APAEC 2025 total, all borders", totals["apaec"], required, "Not verifiable", False),
]


# How much of the 2024-2020 difference on the matched borders is new construction
dates = read("link_dates_2024.csv")
lao_lines = {k: sum(float(r["mw"]) for r in read("thailand_lao_lines.csv") if (int(r["commercial_operation"]) < 2020) == k) for k in (True, False)}
assert lao_lines == {True: 580, False: 375} and sum(lao_lines.values()) == base[TL]
changed = []
for k in sorted(set(base) | set(status2020)):
    d = base.get(k, 0) - status2020.get(k, 0)
    if d and k not in (TL, LV):
        yrs = {int(r["commercial_operation"]) for r in dates if r["connection"] == k}
        changed.append((k, d, sorted(yrs)))
new_mw = sum(d for _, d, y in changed if max(y) > 2020)
old_mw = sum(d for _, d, y in changed if max(y) <= 2020)
assert new_mw == 30 and old_mw == 200 and new_mw + old_mw == (T24 - L24) - (T20 - L20)
sg_extra = 1000.0 - base[SG]
# what was still to be built after 2020: lines dated before 2021 already existed, whatever the 2020 table says
additions_needed = (required - lao_borders) - (T20 - L20 + old_mw)


def state_sum(rows):
    out = {}
    for r in rows:
        for end in (r["end_a"], r["end_b"]):
            out[STATE[end]] = out.get(STATE[end], 0.0) + mw(r, "mw")
    return out


req_state = state_sum(cross)
req_matched = state_sum([r for r in cross if r["no"] not in ("9", "10")])
base_matched = by_state({k: v for k, v in base.items() if k not in (TL, LV)})
sg_matched = by_state({k: v for k, v in sg1000.items() if k not in (TL, LV)})
cross2040 = {k: v for k, v in aims2040.items() if k not in INTERNAL}
R2040 = sum(cross2040.values())
R2040m = R2040 - cross2040["9"] - cross2040["10"]

# ------------------------------------------------ 2. national adequacy, all ten member states
s24, s20, sup, sx = by_state(base), by_state(status2020), by_state(sg1000), by_state(exchange)
states = sorted(ember, key=lambda s: (-s24.get(s, 0), s))
state20x = by_state({k: v for k, v in status2020.items() if k not in (TL, LV)})
no_lc = by_state({k: v for k, v in base.items() if k not in (TL, LV, LC)})
req_no_lc = state_sum([r for r in cross if r["no"] not in ("9", "10", "13")])
def directional(role):
    """Exchange links serve both ends; a one-way purchase serves only the buyer (imports) or seller (exports)."""
    out = by_state(exchange)
    for r in arrangement:
        if mw(r, "power_purchase_mw"):
            out[r[role]] = out.get(r[role], 0.0) + mw(r, "power_purchase_mw")
    return out


imp, exp = directional("purchase_buyer"), directional("purchase_seller")
members = []
for s in states:
    a, u, c, x = s24.get(s, 0.0), sup.get(s, 0.0), s20.get(s, 0.0), sx.get(s, 0.0)
    e = ember[s]
    am, um, rm = base_matched.get(s, 0.0), sg_matched.get(s, 0.0), req_matched.get(s, 0.0)
    members.append(dict(
        state=s, mw24=a, mwsg=u, mw20=c, mwx=x, required=req_state.get(s, 0.0),
        matched=am, required_matched=rm, cov_m=100 * am / rm, cov_m_up=100 * um / rm,
        cov_m20=100 * state20x.get(s, 0.0) / rm, cov_nolc=100 * no_lc.get(s, 0.0) / req_no_lc[s],
        e24=100 * a / T24, h24=50 * a / T24, ex=100 * x / sum(exchange.values()), e20=100 * c / T20,
        total=e["total"] / 1000, renewables=e["renewables"] / 1000, solar_wind=e["solar_wind"] / 1000,
        imp=imp.get(s, 0.0), exp=exp.get(s, 0.0),
        ratio=100 * imp.get(s, 0.0) / e["total"],
        ratio_re=100 * exp.get(s, 0.0) / e["renewables"],
        ratio_re_up=100 * (exp.get(s, 0.0) + u - a) / e["renewables"],
        ratio_up=100 * (imp.get(s, 0.0) + u - a) / e["total"],
        ratio_re_x=100 * x / e["renewables"],
        ratio_vre=100 * exp.get(s, 0.0) / e["solar_wind"],
        # all categories on the 2020 table (direction not given), over 2020 capacity
        ratio20=100 * c / ember20[s]["total"], ratio20_re=100 * c / ember20[s]["renewables"],
        ratio_ember=100 * imp.get(s, 0.0) / (float(em[s, "2024"]["total_gw"]) * 1000),
        cov=100 * a / req_state[s], cov20=100 * c / req_state[s],
        net_imports=netimp[s],
        direction="Import" if netimp[s] > 0 else "Export",
        tested_mw=(imp if netimp[s] > 0 else exp).get(s, 0.0),
        max_twh=(imp if netimp[s] > 0 else exp).get(s, 0.0) * HOURS / 1e6,
        max_twh20=c * HOURS / 1e6))
# EC expert group: 30% of renewable capacity (export potential). EU 2030 target: 15% of installed capacity.
above30 = [m["state"] for m in members if m["ratio_re"] >= 30]
above30x = [m["state"] for m in members if m["ratio_re_x"] >= 30]
above15 = [m["state"] for m in members if m["ratio"] >= 15]
above15_ember = [m["state"] for m in members if m["ratio_ember"] >= 15]
TH_M = next(m for m in members if m["state"] == "Thailand")
th_n1_twh = (TH_M["imp"] - (base[TL] - 700)) * HOURS / 1e6
# sensitivities on the national ratios and the trade test
M0 = {m["state"]: m for m in members}
kh = M0["Cambodia"]
kh_nolc = dict(mw=kh["imp"] - base[LC], ratio=100 * (kh["imp"] - base[LC]) / (kh["total"] * 1000),
               max_twh=(kh["imp"] - base[LC]) * HOURS / 1e6)
kh_nolc["times"] = kh["net_imports"] / kh_nolc["max_twh"]
lao_nolc_ratio_re = 100 * (M0["Lao PDR"]["exp"] - base[LC]) / (M0["Lao PDR"]["renewables"] * 1000)
th_n1_ratio = 100 * (TH_M["imp"] - (base[TL] - 700)) / (TH_M["total"] * 1000)
SWK = base["Sarawak - West Kalimantan"]                       # if export-only from Sarawak
my_swk_import = 100 * (M0["Malaysia"]["imp"] - SWK) / (M0["Malaysia"]["total"] * 1000)
# national sources for the two importers that can be checked
nat = read("national_imports_2024.csv")
nat_twh = {s: sum(mw(r, "imports_gwh") for r in nat if r["member_state"] == s) / 1000 for s in ("Thailand", "Cambodia")}
nat_mw = {s: sum(mw(r, "capacity_mw") for r in nat if r["member_state"] == s) for s in ("Thailand", "Cambodia")}
kh_reg_ratio = 100 * nat_mw["Cambodia"] / 4372            # the regulator's own total, so one source throughout
# Cambodia: the regulator's supply accounts against Ember's
acc = {(r["series"], r["year"]): r for r in read("cambodia_accounts.csv")}
kh_gap = {y: dict(hydro=float(acc["EAC", y]["hydro_twh"]) - float(acc["Ember", y]["hydro_twh"]),
                  imports=float(acc["Ember", y]["imports_twh"]) - float(acc["EAC", y]["imports_twh"]),
                  gen={k: float(acc[k, y]["generation_twh"]) for k in ("EAC", "Ember", "ACE")})
          for y in ("2023", "2024")}
# national ratios again on ACE's own capacity figures for 2024
aesy = {r["member_state"]: r for r in read("aesy2026_capacity_2024.csv")}
for m in members:
    m["ratio_ace"] = 100 * m["imp"] / (float(aesy[m["state"]]["total_gw"]) * 1000)
    m["ratio_re_ace"] = 100 * m["exp"] / float(aesy[m["state"]]["renewables_mw"])
above15_ace = [m["state"] for m in members if m["ratio_ace"] >= 15]
above30_ace = [m["state"] for m in members if m["ratio_re_ace"] >= 30]
th_reg_times = nat_twh["Thailand"] / TH_M["max_twh"]
# the 2022 restatement of the AIMS III requirement printed in the 2024 profiles (p. 51)
domestic25 = sum(mw(r, "mw") for r in req25) - required
restated22 = 15246 - domestic25
restated22_progress = 100 * T24 / restated22
drop25 = sum(mw(r, "mw") for r in req25) - 15246
drop40 = sum(aims2040.values()) - 24585
tz = read("transitionzero_2024_existing.csv")
tz_total = sum(mw(r, "existing_mw") for r in tz)
tz_cross = sum(mw(r, "existing_mw") for r in tz if r["scope"] == "cross-border")
map_other = sum(mw(r, "existing_mw") for r in tz if r["connection"] != TL)   # same labels as the ACE map
map_clean = sum(mw(r, "existing_mw") for r in tz if r["scope"] == "cross-border" and r["lao_generation_route"] == "no")
assert tz_total == 8647 and map_other == 3220

# Lao borders held at present grid-to-grid on both sides of the member-state comparison
held = by_state({k: v for k, v in base.items() if k in (TL, LV)})
for m in members:
    m["cov_held"] = 100 * m["mw24"] / (m["required_matched"] + held.get(m["state"], 0.0))
# Lao PDR without export-only lines: ACE's Thailand figure and the 2020 Vietnam entry stand in for plant capacity
lao_dedicated = 5935 + 1091                             # contracted to Thailand, and hydropower connected to Vietnam
lao_dom_ratio = 100 * M0["Lao PDR"]["imp"] / (M0["Lao PDR"]["total"] * 1000 - lao_dedicated)
# Cambodia without the hydropower that the regulator counts and IRENA does not
kh_dom = 4372 - (1796 - 1337)
kh_dom_ratio = 100 * nat_mw["Cambodia"] / kh_dom
kh_dom_combined = 100 * (nat_mw["Cambodia"] + 1796 - 1337) / kh_dom
link_max_twh = base[LC] * HOURS / 1e6
kh_eac_excess = (277 + 339) - (base["Thailand - Cambodia"] + base["Vietnam - Cambodia"])   # EAC against ACE line figures
kh_noexcess_ratio = 100 * (nat_mw["Cambodia"] - kh_eac_excess) / 4372
lao_dom_ratio_low = 100 * M0["Lao PDR"]["imp"] / (M0["Lao PDR"]["total"] * 1000 - ((status2020[TL] - base[TL]) + status2020[LV]))
kh_dom_noexcess_ratio = 100 * (nat_mw["Cambodia"] - kh_eac_excess) / kh_dom

# Thailand's borders one by one, from EGAT's annual report
plants = read("egat_neighbour_plants_2024.csv")
flow = {(r["flow"], r["partner"]): float(r["gwh"]) for r in read("egat_trade_2024.csv")}
con = [r for r in plants if r["status"] == "operating"]
future = [r for r in plants if r["status"] != "operating"]
hydro, coal = (sum(mw(r, "contracted_mw") for r in con if r["fuel"] == f) for f in ("Hydropower", "Coal"))
new_ppa = sum(mw(r, "contracted_mw") for r in future)
g2g_max = base[TL] * HOURS / 1000                          # GWh
lao_buy = flow["purchase", "Lao PDR"]
my_flow = flow["purchase", "Malaysia"] + flow["sale", "Malaysia"]
assert round(hydro + coal, 1) == 5934.9 and round(lao_buy + flow["purchase", "Malaysia"], 2) == 35985.05
vnp = read("vietnam_lao_plants_2025.csv")
vn = dict(hydro=sum(mw(r, "mw") for r in vnp if r["technology"] == "Hydropower"),
          wind=sum(mw(r, "mw") for r in vnp if r["technology"] == "Wind"),
          early=sum(mw(r, "mw") for r in vnp if r["connected_by_2020"]), n=len(vnp))
vn["total"] = vn["hydro"] + vn["wind"]
vn["all"] = hydro + coal + vn["total"]
vn["renewable"] = hydro + vn["total"]
vn["ren_share"] = 100 * vn["renewable"] / vn["all"]
vn["over_g2g"] = vn["renewable"] / T24
R2040_ = sum(v for k, v in aims2040.items() if k not in INTERNAL)
assert R2040_ == 22180
EGAT2020 = 5420.60                                     # EGAT Annual Report 2020, contracts with Lao plants
assert all(r["fuel"] == "Hydropower" for r in future)
egat = dict(gap2020=status2020[TL] - EGAT2020, gap2020_pct=100 * (status2020[TL] / EGAT2020 - 1), growth=hydro + coal - EGAT2020, hydro=hydro, coal=coal, hydro_share=100 * hydro / (hydro + coal), new_ppa=new_ppa, n=len(con),
            g2g_max=g2g_max / 1000, times=lao_buy / g2g_max, outside=(lao_buy - g2g_max) / 1000,
            outside_share=100 * (1 - g2g_max / lao_buy), con_max=(hydro + coal) * HOURS / 1e6,
            con_use=100 * lao_buy / ((hydro + coal) * HOURS / 1000),
            hydro_over_g2g=hydro / base[TL],
            kh_use=100 * flow["sale", "Cambodia"] / (base["Thailand - Cambodia"] * HOURS / 1000), my_flow=my_flow, my_max=base[TH] * HOURS / 1000,
            my_use=100 * my_flow / (base[TH] * HOURS / 1000), later=hydro + coal + new_ppa,
            sale_use=100 * flow["sale", "Lao PDR"] / g2g_max, ppa_points=100 * new_ppa / R2040_)

# ------------------------------------------------ 3. Malaysia's three unconnected grids
GRID_LINKS = {"Peninsular Malaysia": (SG, TH), "Sarawak": ("Sarawak - West Kalimantan",), "Sabah": ()}
grid_rows = []
for g in grids:
    name, inst, peak = g["grid"], mw(g, "capacity_mw_end2021") - mw(g, "selfgen_mw_end2021"), mw(g, "max_demand_mw_2022")
    c, c1 = sum(base[x] for x in GRID_LINKS[name]), sum(sg1000[x] for x in GRID_LINKS[name])
    grid_rows.append(dict(grid=name, mw=c, mw_up=c1, installed=inst,
                          r_inst=100 * c / inst, r_inst_up=100 * c1 / inst,
                          peak=peak, r_peak=100 * c / peak, r_peak_up=100 * c1 / peak))

# ------------------------------------------------ 4. Malaysia's regional share (diagnostic)
steps = [
    ("Singapore link at 1,000 MW", share(sg1000), "Status or rating"),
    ("Keep only Energy Exchange links", share(exchange), "Arrangement"),
    ("Omit 80 MW Thailand-Malaysia HVAC line", share({**base, TH: 300.0}), "Coverage"),
    ("Split each line between its two ends", B / 2, "Attribution"),
    ("Use 2020 table (incl. generation lines)", share(status2020), "Scope and date"),
]
steps.sort(key=lambda s: -(s[1] - B))
tl_n1 = share({**base, TL: 700.0})

m_base, m_up, m_2020 = malaysia(base), malaysia(upgraded), malaysia(status2020)
comparisons = [
    ("2024 table", "Grid-to-grid", m_base, T24, "Matched"),
    ("2024 table, Singapore link 1,000 MW", "Grid-to-grid", malaysia(sg1000), sum(sg1000.values()), "Matched, one entry revised"),
    ("2024 table, ongoing 525 MW added (link at 1,050 MW)", "Grid-to-grid", m_up, sum(upgraded.values()), "Matched, one entry added"),
    ("2024 table, Energy Exchange links only", "Grid-to-grid", malaysia(exchange), sum(exchange.values()), "Matched"),
    ("2020 status table", "Combined", m_2020, T20, "Matched"),
    ("2024 map note", "Combined", m_base, totals["profiles_map"], "Mismatched"),
    ("APAEC 2026-2030", "Combined", m_base, totals["apaec"], "Mismatched"),
]

# effect of the total alone (Malaysia's MW held at the 2024 table), and the median 2024 share
total_only = {k: 100 * m_base / totals[k] - 100 * m_base / T24 for k in ("profiles_map", "apaec")}
median24 = statistics.median(m["e24"] for m in members if m["mw24"] or m["mw20"])

# ------------------------------------------------ 5. source-table checks
PRINTED = [("Existing", "existing_mw", "existing_mw", 2870, 2870),
           ("Ongoing (up to 2024)", "ongoing_to_2024_mw_low", "ongoing_to_2024_mw_high", 555, 575),
           ("Future", "future_mw_low", "future_mw_high", 9815, 10335),
           ("Total", "total_mw_low", "total_mw_high", 13240, 13780),
           ("AIMS III projection (2040)", "aims3_2040_mw", "aims3_2040_mw", 24585, 24585)]


def rng(a, b):
    return f"{a:,.0f}" if a == b else f"{a:,.0f}-{b:,.0f}"


reconcile = []
for name, lo, hi, plo, phi in PRINTED:
    clo, chi = sum(mw(r, lo) for r in projects), sum(mw(r, hi) for r in projects)
    if (clo, chi) == (plo, phi):
        d = "None"
    elif clo == plo:
        d = f"{phi - chi:,.0f} MW at upper bound"
    else:
        d = f"{plo - clo:,.0f} MW"
    reconcile.append([name, rng(plo, phi), rng(clo, chi), d])

assert sum(aims2040.values()) == 33487
diff2040 = {r["no"]: aims2040.get(r["no"], 0) - mw(r, "aims3_2040_mw") for r in projects}
diff2040 = {k: v for k, v in diff2040.items() if v}
assert diff2040 == {"8a": 71, "9": 4727, "10": 4375}

# numerator / denominator split of the 2024-2020 difference, averaged over the two orders
num = ((100 * m_2020 / T24 - B) + (share(status2020) - 100 * m_base / T20)) / 2
den = (share(status2020) - B) - num

# the years of EGAT trade that were retrieved. Hongsa is the only coal plant in Lao PDR, so its reported net generation caps the coal
# in Thailand's purchases; its contracts (1,473 MW to EGAT, 100 MW to the Lao utility) give the estimate.
HONGSA = {r["year"]: float(r["net_generation_gwh"]) for r in read("hongsa_generation.csv")}
EDL_MW = 100.0
SPLIT = coal / (coal + EDL_MW)
yr = {}
for r in read("egat_trade_years.csv"):
    d = yr.setdefault(r["year"], {})
    d[r["flow"], r["partner"]] = float(r["gwh"])
    if r["contracted_lao_mw"]:
        d["mw"] = float(r["contracted_lao_mw"])
years = []
for y, d in yr.items():
    h = (8784 if int(y) % 4 == 0 else 8760) / 1000          # GWh per MW
    b = d["purchase", "Lao PDR"]
    my = d["purchase", "Malaysia"] + d["sale", "Malaysia"]
    lo = d["sale", "Lao PDR"]
    years.append(dict(year=y, buy=b, lao_sale=lo, lao_sale_use=100 * lo / (base[TL] * h), times=b / (base[TL] * h), use=100 * b / (d["mw"] * h),
                      hongsa=HONGSA[y] / 1000, hydro=(b - HONGSA[y]) / 1000, hydro_pct=100 * (1 - HONGSA[y] / b),
                      coal_max_pct=100 * HONGSA[y] / b, hydro_est=(b - SPLIT * HONGSA[y]) / 1000,
                      hydro_est_pct=100 * (1 - SPLIT * HONGSA[y] / b), coal_est_pct=100 * SPLIT * HONGSA[y] / b,
                      roundtrip_pct=100 * (1 - (HONGSA[y] + lo) / b),
                      my=my, my_use=100 * my / (base[TH] * h), kh=d["sale", "Cambodia"],
                      kh_use=100 * d["sale", "Cambodia"] / (base["Thailand - Cambodia"] * h)))
assert years[-1]["buy"] == lao_buy
# the coal plant's output also stays below what its contracted capacity could deliver, so the cap binds
assert all(HONGSA[y] < coal * (8784 if int(y) % 4 == 0 else 8760) / 1000 for y in HONGSA)
fuel = dict(growth=(years[-1]["buy"] - years[0]["buy"]) / 1000, coal_growth=years[-1]["hongsa"] - years[0]["hongsa"],
            coal_capacity_pct=100 * coal / (hydro + coal), split=100 * SPLIT, non_hydro_pct=100 * (95 + 228) / years[-1]["buy"])
fuel["hydro_growth_pct"] = 100 * (1 - fuel["coal_growth"] / fuel["growth"])
# the seasonal pattern, 2017 to the third quarter of 2026: Thailand's monthly imports (EPPO, Table 5.2-2) against Hongsa's quarterly net output
monthly = [r for r in read("thailand_monthly_2017_2026.csv")]
QUARTER = {m: "Q" + str(i // 3 + 1) for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
season = {}
for r in read("hongsa_quarterly.csv"):
    y, q = r["year"], r["quarter"]
    rows_ = [m for m in monthly if m["year"] == y and QUARTER[m["month"]] == q]
    d = {k: sum(float(m[c]) for m in rows_) / 1000 for k, c in
         (("imports", "imported_gwh"), ("own_hydro", "hydro_gwh"), ("own_re", "renewable_energy_gwh"), ("total", "total_gwh"))}
    d["hongsa"] = float(r["net_generation_gwh"]) / 1000
    d["other"] = d["imports"] - d["hongsa"]                 # at least this much did not come from the coal plant
    d["domestic"] = d["own_hydro"] + d["own_re"]
    season[y + q] = d
t25 = {(r["flow"], r["partner"]): float(r["gwh"]) for r in read("egat_trade_2025.csv")}
# monthly ceiling: all nine Lao stations at full contracted capacity in every hour of the month
import calendar
MON = list(QUARTER)
ceiling = {}
for r in monthly:
    top = (hydro + coal) * 24 * calendar.monthrange(int(r["year"]), MON.index(r["month"]) + 1)[1] / 1000
    ceiling[r["year"] + r["month"]] = dict(imports=float(r["imported_gwh"]), top=top, pct=100 * float(r["imported_gwh"]) / top)
sep25 = dict(ceiling["2025SEP"], excess=ceiling["2025SEP"]["imports"] - ceiling["2025SEP"]["top"],
             floor=ceiling["2025SEP"]["imports"] - ceiling["2025SEP"]["top"] - t25["purchase", "Malaysia"])
assert sep25["floor"] > 0 and [k for k, v in ceiling.items() if v["pct"] > 100 and k[:4] >= "2023"] == ["2025SEP", "2026SEP"]
HQ = {"Q1": 90, "Q2": 91, "Q3": 92, "Q4": 92}
for k, d in season.items():
    d["cf"] = 100 * d["other"] * 1000 / (hydro * 24 * (HQ[k[4:]] + (k == "2024Q1")) / 1000)
for y in map(str, range(2018, 2026)):                        # quarters add to the published year
    assert abs(sum(d["hongsa"] for k, d in season.items() if k[:4] == y) * 1000 - HONGSA[y]) < 1.5
# eight years of all Thai imports (EPPO), which include a little from Malaysia
annual = []
for r in read("thailand_imports_2018_2025.csv"):
    g_ = float(r["imported_gwh"])
    annual.append(dict(year=r["year"], cap=float(r["import_capacity_mw"]), imports=g_, hongsa=HONGSA[r["year"]],
                       other=(g_ - HONGSA[r["year"]]) / 1000, other_pct=100 * (1 - HONGSA[r["year"]] / g_)))
assert len(annual) == 8
AN = {a["year"]: a for a in annual}
# hydropower contracted at year end = import capacity less the coal plant and the 300 MW link to Malaysia. Output per MW is
# computed only for years in which no station was added (three entered in 2019, Nam Theun 1 in August 2022).
for i, a in enumerate(annual):
    a["hydro_mw"] = a["cap"] - coal - 300
    full = i == 0 or abs(a["cap"] - annual[i - 1]["cap"]) < 1
    a["cf"] = 100 * a["other"] * 1000 / (a["hydro_mw"] * (8784 if int(a["year"]) % 4 == 0 else 8760) / 1000) if full else None
assert abs(AN["2025"]["hydro_mw"] - hydro) < 0.2 and [a["year"] for a in annual if a["cf"] is None] == ["2019", "2022"]
assert abs(t25["purchase", "Lao PDR"] + t25["purchase", "Malaysia"] - AN["2025"]["imports"]) < 0.1
assert abs(t25["sale", "Cambodia"] - 317.15) < 0.01
chg = lambda k, a, b: 100 * (AN[b][k] / AN[a][k] - 1)
decoupling = dict(hydro_mw_18_25=chg("hydro_mw", "2018", "2025"), other_18_25=chg("other", "2018", "2025"), other_22_25=chg("other", "2022", "2025"),
                  other_20_21=chg("other", "2020", "2021"), other_19_21=chg("other", "2019", "2021"), other_23_25=chg("other", "2023", "2025"))
# two-sided bound on the fuel of the 2024 purchases: the Lao utility takes between nothing and its contracted 100 MW all year
edl_max = EDL_MW * 8784 / 1000
bound = dict(coal_low=100 * (HONGSA["2024"] - edl_max) / lao_buy, coal_high=100 * HONGSA["2024"] / lao_buy,
             hydro_low=100 * (1 - HONGSA["2024"] / lao_buy), hydro_high=100 * (1 - (HONGSA["2024"] - edl_max) / lao_buy), edl_twh=edl_max / 1000,
             hydro_low25=100 * (1 - HONGSA["2025"] / t25["purchase", "Lao PDR"]), hydro_high25=100 * (1 - (HONGSA["2025"] - EDL_MW * 8.76) / t25["purchase", "Lao PDR"]),
             roundtrip25=100 * (1 - (HONGSA["2025"] + t25["sale", "Lao PDR"]) / t25["purchase", "Lao PDR"]), cambodia_drop=100 * (1 - t25["sale", "Cambodia"] / flow["sale", "Cambodia"]),
             hydro_low_twh=(lao_buy - HONGSA["2024"]) / 1000, hydro_high_twh=(lao_buy - HONGSA["2024"] + edl_max) / 1000)
swing = {y: max(float(r["imported_gwh"]) for r in monthly if r["year"] == y) / min(float(r["imported_gwh"]) for r in monthly if r["year"] == y)
         for y in ("2024", "2025")}
# two checks on all export plants and on 2024: Phongsavath (2024), Fig. 9.2; ACE yearbook Tables 5.7 and 6.13
EXPORT_PLANTS = dict(mw=7160.0, hydro_mw=5382.0, coal_mw=1778.0, gwh=37710.0, hongsa_gwh=12200.0)
export_check = dict(noncoal_pct=100 * (1 - EXPORT_PLANTS["hongsa_gwh"] / EXPORT_PLANTS["gwh"]),
                    yearbook_nonre=52.9 - 40.578)
# from the 2020 table to the APAEC total
bridge = [("Existing in the 2020 table", T20, "-"),
          ("Plants supplying Thailand, 5,427 to 5,935", hydro + coal - status2020[TL], "Growth: one plant"),
          ("Hydropower plants supplying Vietnam, 538 to 1,091", vn["hydro"] - status2020[LV], "Growth; dates partly unknown"),
          ("Thailand-Lao PDR grid-to-grid lines", base[TL], "Scope: absent from the 2020 table"),
          ("Changes on other borders", (T24 - L24) - (T20 - L20), "30 new line, 200 on older lines")]
bridge_sum = sum(b[1] for b in bridge)

# 2023 purchases (EGAT 2024 report, p. 221) and two more plants marked as operating only in the Vietnamese article's Table 2
buy23 = next(float(r["gwh"]) for r in read("egat_trade_2023.csv") if r["partner"] == "Lao PDR") / 1000
extra = {r["plant"]: float(r["mw"]) for r in read("vietnam_lao_plants_table2_only.csv")}

# what is missing against the renewable scenario, by link, with the Singapore upgrade counted
NAMES = {r["no"]: r["connection"] for r in projects}
fut = {r["no"]: rng(mw(r, "future_mw_low"), mw(r, "future_mw_high")) if r["future_mw_low"] else "TBC" for r in projects}
fut["7"] = "500; 196 (TBC) on profile page"
fut["16"] = "3,400 (as Batam-Singapore); 1,600 on profile page"
fut["4"] += " (TBC)"
assert fut["15"] == "TBC"
fut["15"] = "TBC; date 2029, or 2034 in Updates 2025"
missing_rows = []
for r in cross:
    if r["no"] in ("9", "10"):
        continue
    e = base.get(NAMES[r["no"]], 0) + (SGX if r["no"] == "1" else 0)
    missing_rows.append([NAMES[r["no"]], mw(r, "mw"), e, mw(r, "mw") - e, pdp[r["no"]], fut[r["no"]]])
missing_rows.sort(key=lambda x: -x[3])
missing_total = sum(x[3] for x in missing_rows)
assert missing_total == M_R - M_E - SGX and all(x[3] >= 0 for x in missing_rows)
top3 = sum(x[3] for x in missing_rows[:3])
pdp_need = pdp_req - (T20 - L20 + old_mw)

# the same over every combination of the choices, no link counted beyond its scenario value
miss_combos = []
for case, sc in (("RE Target", {r["no"]: mw(r, "mw") for r in req25}), ("Optimum", opt)):
    for sgx, vcx, no_lc_, no_mm in itertools.product(SGS, (0, VCX), (0, 1), (0, 1)):
        rows_ = {r["no"]: (sc[r["no"]], base.get(NAMES[r["no"]], 0) + (sgx if r["no"] == "1" else 0) + (vcx if NAMES[r["no"]] == VC else 0))
                 for r in cross if r["no"] not in ("9", "10") and not (no_lc_ and r["no"] == "13") and not (no_mm and r["no"] == "11")}
        gaps = {n: max(q_ - e_, 0) for n, (q_, e_) in rows_.items()}
        big = sorted(gaps, key=lambda n: -gaps[n])[:2 if no_mm else 3]
        met_ = sum(min(q_, e_) for q_, e_ in rows_.values())
        miss_combos.append(dict(case=case, sg=sgx, vc=vcx, no_lc=no_lc_, no_mm=no_mm, big=big, top=100 * sum(gaps[n] for n in big) / sum(gaps.values()), pct=100 * met_ / sum(q_ for q_, _ in rows_.values())))
names3 = {r["no"] for r in cross if NAMES[r["no"]] in {x[0] for x in missing_rows[:3]}}
assert all(set(c["big"]) == names3 - ({"11"} if c["no_mm"] else set()) for c in miss_combos)
miss_range = {k: [f_(c[v] for c in miss_combos if c["no_mm"] == m) for f_ in (min, max)] for k, m, v in (("top_mm", 0, "top"), ("top_nomm", 1, "top"))}
miss_range["pct"] = [f_(c["pct"] for c in miss_combos) for f_ in (min, max)]

g40 = {r["no"]: max(cross2040[r["no"]] - base.get(NAMES[r["no"]], 0) - (SGX if r["no"] == "1" else 0), 0) for r in cross if r["no"] not in ("9", "10")}
miss_range["top40"] = 100 * sum(g40[n] for n in names3) / sum(g40.values())
miss_range["rank40"] = [(NAMES[n], g40[n]) for n in sorted(g40, key=lambda n: -g40[n])[:6]]

# central reading (Singapore link at 1,000 MW) with one choice changed at a time
_c, _lc = M_E + SGX, mw(next(r for r in cross if NAMES[r["no"]] == LC), "mw")
one_at_a_time = dict(central=100 * _c / M_R, singapore_525=100 * M_E / M_R, singapore_1050=100 * (_c + 50) / M_R,
                     vietnam_cambodia_400=100 * (_c + 200) / M_R, without_lao_cambodia=100 * (_c - base[LC]) / (M_R - _lc),
                     without_thailand_myanmar=100 * _c / (M_R - mm_req), optimum=100 * _c / opt_req)

# does the imported supply fit Thailand's seasons? Averages in GW by quarter, first quarter of 2017 to third quarter of 2026
import datetime as dt
import statistics as st


def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (z - mb) for x, z in zip(a, b)) / (sum((x - ma) ** 2 for x in a) * sum((z - mb) ** 2 for z in b)) ** 0.5


fit = {}
for k in season:
    y, i = int(k[:4]), int(k[5])
    hours = 24 * sum(calendar.monthrange(y, m)[1] for m in range(3 * i - 2, 3 * i + 1))
    g = {n: 1000 * season[k][n] / hours for n in ("domestic", "other", "hongsa", "total", "imports")}
    fit[k] = dict(g, before=g["total"] - g["domestic"], after=g["total"] - g["domestic"] - g["other"], coal_pct=100 * g["hongsa"] / g["imports"])
FY = [str(y) for y in range(2017, 2026)]
FULL = [k for k in fit if k[:4] in FY]
ymean = {(y, n): st.mean(fit[k][n] for k in fit if k[:4] == y) for y in FY for n in ("domestic", "other", "total", "before", "after")}
dev = {n: [fit[k][n] - ymean[k[:4], n] for k in FULL] for n in ("domestic", "other", "total", "before", "after")}
sd = lambda v: (sum(x * x for x in v) / len(v)) ** 0.5
profile = {n: {q: 100 * st.mean(fit[y + q][n] / ymean[y, n] for y in FY) for q in ("Q1", "Q2", "Q3", "Q4")} for n in ("domestic", "other", "total")}
rel = lambda q: [100 * fit[y + q]["other"] / ymean[y, "other"] for y in FY]
def drop_year(fn):
    return [fn([i for i, k in enumerate(FULL) if k[:4] != y]) for y in FY]
r_dom = lambda ix: corr([dev["domestic"][i] for i in ix], [dev["other"][i] for i in ix])
change = lambda ix: sd([dev["after"][i] for i in ix]) - sd([dev["before"][i] for i in ix])
# hydropower under contract; Nam Theun 1 (August 2022) is counted for all of 2022, since it may have sent trial output; three stations joined late in 2019, so that year has no yearly value
C18, C20 = AN["2018"]["hydro_mw"], egat["hydro"] - egat["growth"]
assert abs(C20 - AN["2020"]["hydro_mw"]) < 1
CAP = {"2017": C18, "2018": C18, "2019": None, "2020": C20, "2021": C20, **{y: egat["hydro"] for y in ("2022", "2023", "2024", "2025")}}
need_q2 = {n: st.mean(fit[y + "Q2"][n] for y in FY) for n in ("before", "after", "other")}
# monthly check on all imports, since Hongsa's output is published by quarter only
MO = [(r["year"], r["month"], 24 * calendar.monthrange(int(r["year"]), MON.index(r["month"]) + 1)[1], r) for r in monthly if r["year"] in FY]
NM = len(MO)
assert NM == 108
mval = {n: [fn(r) * 1000 / h / 1000 for _, _, h, r in MO] for n, fn in (("imports", lambda r: float(r["imported_gwh"])), ("total", lambda r: float(r["total_gwh"])),
        ("before", lambda r: float(r["total_gwh"]) - float(r["hydro_gwh"]) - float(r["renewable_energy_gwh"])))}
mval["after"] = [a - c for a, c in zip(mval["before"], mval["imports"])]
mdev = {n: [v[i] - st.mean(v[k] for k in range(NM) if MO[k][0] == MO[i][0]) for i in range(NM)] for n, v in mval.items()}
# Hongsa spread evenly over the hours of each quarter, which gives an approximate monthly series for the imports other than coal
mval["other"] = [v - fit[y + QUARTER[m]]["hongsa"] for v, (y, m, _, _) in zip(mval["imports"], MO)]
mval["after_other"] = [a - c for a, c in zip(mval["before"], mval["other"])]
for n in ("other", "after_other"):
    mdev[n] = [mval[n][i] - st.mean(mval[n][k] for k in range(NM) if MO[k][0] == MO[i][0]) for i in range(NM)]
mpeak = {n: {y: max((i for i in range(NM) if MO[i][0] == y), key=lambda i: mval[n][i]) for y in FY} for n in ("imports", "total")}
month_check = dict(sd_after_other=sd(mdev['after_other']), r_need_other=corr(mdev['before'], mdev['other']), r_dem_other=corr(mdev['total'], mdev['other']),
                   best=sum(a * b for a, b in zip(mdev['before'], mdev['other'])) / sum(b * b for b in mdev['other']), q_after_all=sd([dev['after'][i] - (fit[k]['hongsa'] - st.mean(fit[q]['hongsa'] for q in FULL if q[:4] == k[:4])) for i, k in enumerate(FULL)]),
                   sd_before=sd(mdev["before"]), sd_after=sd(mdev["after"]), r_dem=corr(mdev["total"], mdev["imports"]), r_need=corr(mdev["before"], mdev["imports"]),
                   peak={n: {y: MO[i][1] for y, i in v.items()} for n, v in mpeak.items()})
best = sum(a * b for a, b in zip(dev["before"], dev["other"])) / sum(b * b for b in dev["other"])      # scale that minimises the variation
met = {q: 100 * sum(fit[y + q]["other"] for y in FY) / sum(fit[y + q]["before"] for y in FY) for q in ("Q1", "Q2", "Q3", "Q4")}
swing_y = {y: [max(fit[k][n] for k in fit if k[:4] == y) - min(fit[k][n] for k in fit if k[:4] == y) for n in ("before", "after")] for y in FY}
seasonal = dict(n=len(fit), n_full=len(FULL), level_pct=100 * st.mean(fit[k]["other"] for k in FULL) / st.mean(fit[k]["before"] for k in FULL),
                mean_other=st.mean(fit[k]["other"] for k in FULL), mean_before=st.mean(fit[k]["before"] for k in FULL),
                sd_before=sd(dev["before"]), sd_after=sd(dev["after"]), sd_other=sd(dev["other"]), sd_dom=sd(dev["domestic"]),
                r_dom=r_dom(range(len(FULL))), r_dom_range=[min(drop_year(r_dom)), max(drop_year(r_dom))],
                r_dem=corr(dev["total"], dev["other"]), change_range=[min(drop_year(change)), max(drop_year(change))],
                q2=[min(rel("Q2")), max(rel("Q2")), st.mean(rel("Q2"))], q3=[min(rel("Q3")), max(rel("Q3"))], swing=swing_y, profile=profile,
                coal_q2=[min(fit[k]["coal_pct"] for k in fit if k[4:] == "Q2"), max(fit[k]["coal_pct"] for k in fit if k[4:] == "Q2")],
                coal_q3=[min(fit[k]["coal_pct"] for k in fit if k[4:] == "Q3"), max(fit[k]["coal_pct"] for k in fit if k[4:] == "Q3")],
                best=best, met=met, need_q2=need_q2, month=month_check, cap=CAP, r_need=corr(dev["before"], dev["other"]),
                smaller=[y for y in FY if swing_y[y][1] < swing_y[y][0]])
QS = ("Q1", "Q2", "Q3", "Q4")                                # the timing: imports peak in the third quarter every year, demand in the second except in 2020
assert all(max(QS, key=lambda q: fit[y + q]["other"]) == "Q3" for y in FY)
assert [y for y in FY if max(QS, key=lambda q: fit[y + q]["total"]) != "Q2"] == ["2020"] and max(QS, key=lambda q: fit["2020" + q]["total"]) == "Q1"
assert max(("Q1", "Q2", "Q3"), key=lambda q: fit["2026" + q]["total"]) == "Q2" and max(("Q1", "Q2", "Q3"), key=lambda q: fit["2026" + q]["other"]) == "Q3"
# what arrives in the second quarter, when demand peaks, per megawatt under contract
CAPQ = {y: C18 if y < "2020" else C20 if y < "2022" else egat["hydro"] for y in FY + ["2026"]}      # three stations joined after June 2019
peakq = {y: dict(cap=CAPQ[y], other=fit[y + "Q2"]["other"], pct=100 * fit[y + "Q2"]["other"] * 1000 / CAPQ[y], need=fit[y + "Q2"]["before"], hongsa=fit[y + "Q2"]["hongsa"],
                 hongsa_pct=100 * fit[y + "Q2"]["hongsa"] * 1000 / coal, met=100 * fit[y + "Q2"]["other"] / fit[y + "Q2"]["before"],
                 new=egat["new_ppa"] / 1000 * fit[y + "Q2"]["other"] * 1000 / CAPQ[y], own=season[y + "Q2"]["own_hydro"]) for y in CAPQ}
ANNUAL_PEAK = {"2023": "MAY", "2024": "APR", "2025": "APR"}                                       # 6 May 21:41, 29 April 20:56, 25 April 22:18 (EGAT)
peakm = {}
for y, m in ANNUAL_PEAK.items():
    i = next(i for i in range(NM) if MO[i][:2] == (y, m))
    peakm[y] = dict(other=mval["other"][i], pct=100 * mval["other"][i] * 1000 / CAPQ[y], rel=100 * mval["other"][i] / st.mean(mval["other"][k] for k in range(NM) if MO[k][0] == y))
both = 100 * st.mean((fit[y + "Q2"]["domestic"] + fit[y + "Q2"]["other"]) for y in FY) / st.mean(fit[k]["domestic"] + fit[k]["other"] for k in FULL)
rain = {(r["year"], int(r["month"])): float(r["mm_mean_of_8_points"]) for r in read("era5_rainfall_lao.csv")}
amj = lambda y: sum(rain[str(y), k] for k in (4, 5, 6))
wet = lambda y: sum(rain[str(y - 1), k] for k in range(5, 11))                                     # May to October of the year before
NORM = range(1992, 2021)
for y, v in peakq.items():
    v.update(rain=100 * amj(int(y)) / st.mean(amj(k) for k in NORM), wet=100 * wet(int(y)) / st.mean(wet(k) for k in NORM),
             year_pct=100 * sum(season[y + q]["other"] for q in QS) * 1e6 / (CAP[y] * (8784 if int(y) % 4 == 0 else 8760)) if CAP.get(y) else None, pct_edl=100 * (v["other"] + 0.1) * 1000 / v["cap"])
nt1 = dict(pct=100 * peakq["2022"]["other"] * 1000 / C20)      # without Nam Theun 1 in the capacity of 2022
rain_rank = sum(amj(k) < amj(2023) for k in NORM) + 1
ace25 = dict(cross=restated22, lao=restated22 - M_R, table=100 * T24 / restated22, upgraded=100 * (T24 + SGX) / restated22)
# variation between years of the ratio, by quarter, with Nam Theun 1 counted in all of 2022
qcv = {}
for q in ("Q1", "Q2", "Q3", "Q4"):
    v = [fit[y + q]["other"] / (CAP["2021"] if y == "2021" else egat["hydro"]) for y in FY if y > "2020"]
    qcv[q] = 100 * sd([x - st.mean(v) for x in v]) / st.mean(v)
# 2023 against the mean of the other four full years, by quarter and for the year; no capacity enters
OTH = ["2021", "2022", "2024", "2025"]
weak = {q: 100 * (fit["2023" + q]["other"] / st.mean(fit[y + q]["other"] for y in OTH) - 1) for q in ("Q1", "Q2", "Q3", "Q4")}
weak["year"] = 100 * (ymean["2023", "other"] / st.mean(ymean[y, "other"] for y in OTH) - 1)
weak["need"] = 100 * (fit["2023Q2"]["before"] / st.mean(fit[y + "Q2"]["before"] for y in OTH) - 1)
weak["coal"] = 100 * (fit["2023Q2"]["hongsa"] / st.mean(fit[y + "Q2"]["hongsa"] for y in OTH) - 1)
weak["q1_ratio"] = 100 * fit["2023Q1"]["other"] * 1000 / egat["hydro"]
twh = lambda y, q: season[y + q]["other"]
weak["q2_loss"] = st.mean(twh(y, "Q2") for y in OTH) - twh("2023", "Q2")
weak["year_loss"] = st.mean(sum(twh(y, q) for q in QS) for y in OTH) - sum(twh("2023", q) for q in QS)
weak["q1_lowest"] = min(FY + ["2026"], key=lambda y: fit[y + "Q1"]["other"]) == "2023"
for y, v in peakq.items():
    am = lambda k: rain[str(k), 4] + rain[str(k), 5]
    v["rain45"] = 100 * am(int(y)) / st.mean(am(k) for k in NORM)
# March to May, which holds the month of highest average demand in every year; Hongsa spread evenly within quarters
MAM = {}
for y in FY:
    ix = [i for i in range(NM) if MO[i][0] == y and MO[i][1] in ("MAR", "APR", "MAY")]
    v = sum(mval["other"][i] * MO[i][2] for i in ix) / sum(MO[i][2] for i in ix)
    MAM[y] = 100 * v * 1000 / CAPQ[y]
mam_gw = {y: MAM[y] * CAPQ[y] / 1e5 for y in FY}
weak["mam"] = 100 * (mam_gw["2023"] / st.mean(mam_gw[y] for y in OTH) - 1)
CY = [y for y in FY if peakq[y]["year_pct"]]
# the ratio in each quarter, in March-May and over the year, 2020 to 2025, and each year against the mean of the others.
# early=True counts Nam Theun 1 in all of 2022 (main case), False from 12 August 2022
def deviations(years, early):
    full, a22 = egat["hydro"], (dt.date(2022, 12, 31) - dt.date(2022, 8, 12)).days + 1
    def cap_(y, q):
        if y != "2022" or early:
            return C20 if y < "2022" else full
        return {"Q1": C20, "Q2": C20, "mam": C20, "Q3": C20 + (full - C20) * (a22 - 92) / 92, "Q4": full, "year": C20 + (full - C20) * a22 / 365}[q]
    ra = {y: {**{q: 1e5 * fit[y + q]["other"] / cap_(y, q) for q in QS}, "mam": 1e5 * mam_gw[y] / cap_(y, "mam"),
              "year": 1e8 * sum(season[y + q]["other"] for q in QS) / (cap_(y, "year") * (8784 if int(y) % 4 == 0 else 8760))} for y in years}
    de = {k: {y: 100 * (ra[y][k] / st.mean(ra[z][k] for z in years if z != y) - 1) for y in years} for k in (*QS, "mam", "year")}
    return dict(ratio=ra, dev=de, mad={k: st.mean(abs(x) for x in v.values()) for k, v in de.items()})
Y6 = ["2020", "2021", "2022", "2023", "2024", "2025"]
adj = dict(main=deviations(Y6, True), late=deviations(Y6, False))
loo = {y: deviations([z for z in Y6 if z != y], True)["mad"] for y in Y6}      # each year left out in turn
for v in (adj["main"]["mad"], adj["late"]["mad"], *loo.values()):
    v["quarters"], v["times"] = st.mean(v[q] for q in QS), v["Q2"] / v["year"]
top_q = {y: max(QS, key=lambda q: v[q]) for y, v in loo.items()}
assert [y for y, q in top_q.items() if q != "Q2"] == ["2023"] and top_q["2023"] == "Q4"       # April-June varies most only if 2023 is included
devs = adj["main"]["dev"]
weak["r_year"] = [corr([peakq[y]["year_pct"] for y in v], [peakq[y]["pct"] for y in v]) for v in (CY, [y for y in CY if y >= "2020"])]
weak["change"] = {k: fit["2023Q2"][k] - fit["2022Q2"][k] for k in ("before", "other")}
# what moves with the second-quarter ratio over ten years: rainfall in four windows and Thailand's own hydropower
YY = list(peakq)
RAINW = dict(apr_may=lambda y: rain[str(y), 4] + rain[str(y), 5], apr_jun=amj, wet=wet,
             nov_mar=lambda y: rain[str(y - 1), 11] + rain[str(y - 1), 12] + sum(rain[str(y), k] for k in (1, 2, 3)))
ratio = [peakq[y]["pct"] for y in YY]
drivers = {n: [corr([f(int(y)) for y in YY], ratio), corr([f(int(y)) for y in YY[3:]], ratio[3:]),
               min(corr([f(int(y)) for y in YY if y != d], [peakq[y]["pct"] for y in YY if y != d]) for d in YY)] for n, f in RAINW.items()}
alt = [nt1["pct"] if y == "2022" else peakq[y]["pct"] for y in YY]
nt1["drivers"] = {n: corr([f(int(y)) for y in YY], alt) for n, f in RAINW.items()}
drivers["own"] = [corr([peakq[y]["own"] for y in YY], ratio), corr([peakq[y]["own"] for y in YY[3:]], ratio[3:]), None]
q2rel = {y: 100 * fit[y + "Q2"]["other"] / ymean[y, "other"] for y in FY}
since20 = [v["pct"] for y, v in peakq.items() if y >= "2020"]
# two stations for which the operator publishes quarterly sales: Xayaburi (1,220 MW) and Nam Ngum 2 (596.6 MW), April to June
CKMW = 1220 + 596.6
ck = {}
for r in read("ck_power_second_quarter.csv"):
    y, x_, n_ = r["year"], float(r["xayaburi_gwh"]), float(r["nam_ngum_2_gwh"])
    rest = season[y + "Q2"]["other"] * 1000 - x_ - n_
    ck[y] = dict(xay=x_, nn2=n_, both=x_ + n_, pct=100 * (x_ + n_) / (CKMW * 2.184), inflow=float(r["nam_ngum_2_inflow_mcm"]), rest=rest, rest_pct=100 * rest / ((CAPQ[y] - CKMW) * 2.184))
CKM = st.mean(ck[y]["both"] for y in OTH)
ck_sum = dict(mw=CKMW, share=100 * CKMW / egat["hydro"], drop23=100 * (1 - ck["2023"]["both"] / CKM), rest_drop23=100 * (1 - ck["2023"]["rest"] / st.mean(ck[y]["rest"] for y in OTH)),
              r=corr([ck[y]["pct"] for y in ck], [peakq[y]["pct"] for y in ck]))
DOC = CKMW + 948 + 514.3                                     # plus Nam Theun 2 and Nam Theun 1 (EGCO press release, 2Q 2023)
ck_sum["doc"] = 100 * DOC / egat["hydro"]
ck_sum["doc_no_nt1"] = 100 * (DOC - 514.3) / egat["hydro"]
MAIN3 = 1400 + 763 + 897                                    # Luang Prabang, Pak Lay, Pak Beng: on the Mekong, like Xayaburi
xr = {y: 100 * v["xay"] / (1220 * 2.184) for y, v in ck.items()}
ck_sum.update(main3=MAIN3, main3_pct=100 * MAIN3 / egat["new_ppa"], xr=[min(xr.values()), max(xr.values())], main3_gw=[MAIN3 * fn(xr.values()) / 1e5 for fn in (min, max)])
gas = {}
for r in read("thailand_gas_monthly_2017_2025.csv"):
    if r["month"] in ("APR", "MAY", "JUN"):
        gas[r["year"]] = gas.get(r["year"], 0) + float(r["natural_gas_gwh"]) / 2184
versus = dict(mam=100 * (mam_gw["2023"] / mam_gw["2020"] - 1), year=100 * (sum(season["2023" + q]["other"] for q in QS) / sum(season["2020" + q]["other"] for q in QS) - 1), q2=100 * (season["2023Q2"]["other"] / season["2020Q2"]["other"] - 1))
seasonal.update(adj=adj, loo=loo, ck=ck, ck_sum=ck_sum, gas=gas, versus=versus, mam=MAM, drivers=drivers, q2rel=q2rel, new_range=[egat["new_ppa"] / 1e5 * f_(since20) for f_ in (min, max)], weak=weak, qcv=qcv, nt1=nt1, rain_rank=rain_rank, ace25=ace25, peakq=peakq, peakm=peakm, both_q2=both, q2_share=100 * need_q2["other"] / seasonal["mean_other"])
results = dict(
    seasonal=seasonal, fit=fit, miss_range=miss_range, lao_dom=[lao_dom_ratio_low, lao_dom_ratio], 
    base=B, half=B / 2, upgraded=share(upgraded), sg1000=share(sg1000), status2020=share(status2020),
    status2020_half=share(status2020) / 2, malaysia_exchange=share(exchange), tl_n1=tl_n1,
    malaysia_mw=[m_base, m_up, m_2020], exchange_mw=sum(exchange.values()),
    purchase_mw=T24 - sum(exchange.values()), totals=[T24, sum(upgraded.values()), T20],
    required=required, lao_borders=lao_borders, restated=restated,
    progress=[(n, v, d, 100 * v / d, 100 * (v + SGX) / d if u else None, c) for n, v, d, c, u in progress],
    combos=combos, over_half=len(over_half), matched_part=100 * M_R / required,
    combo_range=[min(c['pct'] for c in combos), max(c['pct'] for c in combos)],
    combo_main=[min(c['pct'] for c in combos if not c['held']), max(c['pct'] for c in combos if not c['held'])],
    n1_2040=100 * (T24 - (base[TL] - 700)) / ace2040, kh_vn_reg=100 * float(next(r["gwh"] for r in read("link_use.csv") if r["connection"] == "Vietnam - Cambodia" and r["year"] == "2024")) / (339 * HOURS / 1000),
    season=season, swing=swing, annual=annual, decoupling=decoupling, bound=bound, sep25=sep25, no_sg_share=100 * new_mw / additions_needed, one_at_a_time=one_at_a_time, prog2040_up=100 * (M_E + SGX) / R2040m, export_check=export_check,
    lao_noexport_pct=100 * M0['Lao PDR']['imp'] / (M0['Lao PDR']['total'] * 1000 - EXPORT_PLANTS['mw']), vn=vn, opt_req=opt_req, egat=egat,
    cross2040=R2040, cross2040_matched=R2040m,
    cov2040=100 * (T24 - L24) / R2040m,
    above30=above30, above30x=above30x, above15=above15, grids=grid_rows, members=members,
    steps=[(n, v, v - B, k) for n, v, k in steps],
    comparisons=[(a, b, n, d, 100 * n / d, c) for a, b, n, d, c in comparisons],
    reconcile=reconcile, diff2040=diff2040, numerator_effect=num, denominator_effect=den,
    total_gap=T20 - T24, tl_lv_gap=(status2020[TL] - base[TL]) + status2020[LV],
    combined_growth_mw=totals["apaec"] - T20, combined_growth=100 * (totals["apaec"] / T20 - 1),
    gentie_growth_mw=totals["updates_gentie"] - 5914, gentie_growth=100 * (totals["updates_gentie"] / 5914 - 1),
    kh_nolc=kh_nolc, lao_nolc_ratio_re=lao_nolc_ratio_re, th_n1_ratio=th_n1_ratio, my_swk_import=my_swk_import,
        nat_twh=nat_twh, nat_mw=nat_mw, kh_reg_ratio=kh_reg_ratio, th_reg_times=th_reg_times,
    restated22=restated22, restated22_progress=restated22_progress, drop25=drop25, drop40=drop40,
    lao_gap25=sum(mw(r, "mw") for r in cross if r["no"] in ("9", "10")) - L24, changed=changed, new_mw=new_mw, old_mw=old_mw, additions_needed=additions_needed,
    new_share=100 * new_mw / additions_needed, new_share_sg=100 * (new_mw + sg_extra) / additions_needed,
    above15_ember=above15_ember, th_n1_twh=th_n1_twh, tz_total=tz_total, tz_cross=tz_cross, map_clean=map_clean,
    converter_share=100 * 300 / m_base,
    kh_gap=kh_gap, above15_ace=above15_ace, above30_ace=above30_ace,
    total_only=total_only, median24=median24,
    rise_up=(T24 - L24) - (T20 - L20) + sg_extra, built_up=new_mw + sg_extra,
    built_up_share=100 * (new_mw + sg_extra) / ((T24 - L24) - (T20 - L20) + sg_extra),
    lao_hydro_share=100 * hydro / (M0["Lao PDR"]["renewables"] * 1000), fuel=fuel,
    times23=buy23 / (base[TL] * 8.76 / 1000),
    ace2040=ace2040, missing=missing_rows, missing_total=missing_total, top3=top3, top3_pct=100 * top3 / missing_total, top3_sg525=100 * top3 / (missing_total + SGX),
    top2_nomm=100 * (top3 - mm_req) / (missing_total - mm_req), pdp_need=pdp_need,
    pdp_built=100 * (new_mw + sg_extra) / pdp_need, pdp_built_table=100 * new_mw / pdp_need, top3_extra=100 * top3 / (M_R - pdp_req),
    years=years, bridge=[b[1] for b in bridge], bridge_sum=bridge_sum, bridge_gap=totals["apaec"] - bridge_sum, pdp_req=pdp_req, later_req=later_req,
    pdp_extra=M_R - pdp_req,
    vn_alt=[len(con) + vn["n"] + len(extra), vn["all"] + sum(extra.values()),
            100 * (hydro + vn["hydro"] + vn["wind"] + sum(extra.values())) / (vn["all"] + sum(extra.values()))],
    new_share_lc=100 * (new_mw + 100) / (additions_needed + 100),     # if the Lao PDR-Cambodia step were new
    vietnam_re_share=100 * ember["Vietnam"]["renewables"] / sum(v["renewables"] for v in ember.values()),
    lao_dom_ratio=lao_dom_ratio, lao_dedicated=lao_dedicated, kh_dom_ratio=kh_dom_ratio,
    kh_dom_combined=kh_dom_combined, link_max_twh=link_max_twh, kh_eac_excess=kh_eac_excess, kh_noexcess_ratio=kh_noexcess_ratio,
    lao_dom_ratio_low=lao_dom_ratio_low, kh_dom_noexcess_ratio=kh_dom_noexcess_ratio,
    malaysia_official_gw=sum(mw(g, "capacity_mw_end2021") for g in grids) / 1000,
    union_projects=len(set(base) | set(status2020)))
(OUT / "results.json").write_text(json.dumps(results, indent=1))


# ------------------------------------------------ LaTeX tables
def small(x, f="{:.2f}"):
    return "<0.01" if 0 < x < 0.005 else f.format(x)


def table(name, spec, header, rows):
    esc = lambda c: str(c).replace("&", r"\&").replace("%", r"\%")
    body = [" & ".join(map(esc, r)) + r" \\" for r in rows]
    (OUT / name).write_text("\n".join([r"\begin{tabular}{@{}" + spec + "@{}}", r"\toprule",
                                        " & ".join(map(esc, header)) + r" \\", r"\midrule",
                                        *body, r"\bottomrule", r"\end{tabular}"]) + "\n")


table("table_totals.tex", "p{5.6cm}rp{3.6cm}p{3.2cm}r",
      ["Source", "MW", "Data as of", "Category", "Projects"],
      [[r["source"], f"{float(r['total_mw']):,.0f}", r["as_of"], r["category"],
        r["operational_projects"] or "-"] for r in read("published_totals.csv") if r["key"] != "updates_g2g"])

p = {r["connection"]: r for r in projects}
link_rows = []
for name, arrangement, status, source in [
        (SG, "Exchange", "Existing. Second 525: ongoing (2020 and 2024 tables), planned HVDC (2024 profile page), about 1,000 in total (EMA, Updates 2025)", "ACE 2021, 2024, 2025; EMA 2022"),
        (TH, "Exchange", "Existing: 300 HVDC (2002; converters expected to expire 2027) and 80 HVAC (1980)", "ACE 2021, 2024"),
        ("Sarawak - West Kalimantan", "Labelled exchange", "Existing (2015; January 2016 in BIMP-EAGA 2026); described as export of up to 230", "ACE 2021, 2024")]:
    link_rows.append([name, f"{status2020[name]:,.0f}", f"{base[name]:,.0f}",
                      f"{mw(p[name], 'ongoing_to_2024_mw_low'):,.0f}" if p[name]["ongoing_to_2024_mw_low"] else "-",
                      arrangement, status, source])
link_rows.append(["Total", f"{m_2020:,.0f}", f"{m_base:,.0f}", f"{m_up - m_base:,.0f}", "-", "-", "-"])
table("table_links.tex", "p{2.4cm}p{1.3cm}p{1.3cm}p{1.3cm}p{1.75cm}p{4.3cm}p{1.8cm}",
      ["Link", "2020 (AIMS III)", "2024 existing (ACE)", "2024 ongoing (ACE)", "Arrangement", "Status", "Source"],
      link_rows)

table("table_share_steps.tex", "p{5.6cm}p{2.4cm}p{2.4cm}p{3.0cm}",
      ["Choice changed", "Malaysia's share (%)", "Change (points)", "Kind"],
      [[n, f"{v:.1f}", f"{v - B:+.1f}", k] for n, v, k in steps])

table("table_reconcile.tex", "p{2.6cm}rrp{1.9cm}",
      ["Column", "Printed", "Sum of cells", "Difference"], reconcile)

table("table_progress_full.tex", "p{5.4cm}p{1.6cm}p{1.8cm}p{2.4cm}p{2.4cm}p{2.4cm}",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Progress, Singapore link at 525 MW (%)",
       "Progress, Singapore link at 1,000 MW (%)", "Comparison"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}", f"{100 * (v + SGX) / d:.1f}" if u else "-", c]
       for n, v, d, c, u in progress])

table("table_progress.tex", "p{5.4cm}p{1.6cm}p{1.8cm}p{2.4cm}p{2.4cm}p{2.4cm}",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Progress, Singapore link at 525 MW (%)",
       "Progress, Singapore link at 1,000 MW (%)", "Comparison"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}", f"{100 * (v + SGX) / d:.1f}" if u else "-", c]
       for n, v, d, c, u in [progress[i] for i in (0, 1, 6, 7, 9, 10)]])

shown = [x for x in missing_rows if x[3] > 100]
rest = [x for x in missing_rows if 0 < x[3] <= 100]
with open(OUT / "table_matrix.tex", "w") as fh:
    fh.write("\\begin{tabular}{@{}p{5.6cm}p{2.2cm}rrrp{3.8cm}@{}}\n\\toprule\nBasis & Category & Malaysia MW & Total MW & Share (\\%) & Comparison \\\\\n\\midrule\n"
             + "".join(f"{a} & {b} & {n:,.0f} & {d:,.0f} & {100 * n / d:.1f} & {c} \\\\\n" for a, b, n, d, c in comparisons)
             + "\\bottomrule\n\\end{tabular}\n")
pdp40 = {r["no"]: mw(r, "mw") for r in read("aims3_2040_base.csv")}
NO = {NAMES[r["no"]]: r["no"] for r in cross}
CASES = {x[0]: (opt[NO[x[0]]], pdp[NO[x[0]]], pdp40[NO[x[0]]]) for x in missing_rows}
casesum = lambda rows: [f"{sum(CASES[x[0]][i] for x in rows):,.0f}" for i in range(3)]
assert sum(pdp40.values()) == 17767 and all(CASES[x[0]][1] == x[4] for x in missing_rows)
assert sum(CASES[x[0]][0] for x in missing_rows) == opt_req
table("table_missing.tex", "p{4.1cm}p{1.7cm}p{1.8cm}p{1.4cm}p{1.6cm}p{1.6cm}p{1.6cm}p{2.4cm}",
      ["Link", "Renewable scenario, 2025", "Existing, with Singapore upgrade", "Missing", "Optimum Case, 2025", "Base Case, 2025", "Base Case, 2040", "Future capacity in ACE's 2024 table"],
      [[n.replace("Sumatera", "Sumatra"), *(f"{v:,.0f}" for v in (a, b, c, *CASES[n], )), z] for n, a, b, c, d, z in shown]
      + [["Other links (" + str(len(rest)) + ")", *(f"{sum(x[i] for x in rest):,.0f}" for i in (1, 2, 3)), *casesum(rest), "-"],
         ["Links with nothing missing (" + str(len(missing_rows) - len(shown) - len(rest)) + ")", *(f"{sum(x[i] for x in missing_rows if x[3] == 0):,.0f}" for i in (1, 2, 3)), *casesum([x for x in missing_rows if x[3] == 0]), "-"],
         ["Total", *(f"{sum(x[i] for x in missing_rows):,.0f}" for i in (1, 2, 3)), *casesum(missing_rows), "-"]])


Y = years
dash = lambda v, fmt: "-" if v is None else format(v, fmt)
LAO_BUY = {y["year"]: y["buy"] for y in years} | {"2025": t25["purchase", "Lao PDR"]}
sg_ = lambda v: "-" if v is None else f"{v:+.0f}".replace("-", "$-$").replace("+0", "0").replace("+", "$+$")
early3 = {y: {q: 1e5 * fit[y + q]["other"] / C18 for q in QS} for y in ("2017", "2018")} | {"2019": {q: 1e5 * fit["2019" + q]["other"] / C18 for q in ("Q1", "Q2")}} | {"2026": {q: 1e5 * fit["2026" + q]["other"] / egat["hydro"] for q in ("Q1", "Q2", "Q3")}}
def prow(y):
    ra = adj["main"]["ratio"].get(y, early3.get(y, {}))
    ra = {**ra, "mam": ra.get("mam", MAM.get(y)), "year": ra.get("year", peakq[y]["year_pct"])}
    return [y, *(dash(ra.get(k), ".0f") for k in (*QS, "mam", "year")), *(sg_(devs[k].get(y)) for k in ("Q2", "mam", "year")), *((f"{ck[y]['xay']:,.0f}", f"{ck[y]['nn2']:,.0f}", f"{ck[y]['inflow']:,.0f}") if y in ck else ("-",) * 3)]
table("table_peakq.tex", "p{0.8cm}p{0.9cm}p{0.9cm}p{0.9cm}p{0.9cm}p{0.9cm}p{0.9cm}p{1.5cm}p{1.5cm}p{1.5cm}p{1.35cm}p{1.45cm}p{1.6cm}",
      ["Year", "Ratio, Jan-Mar", "Ratio, Apr-Jun", "Ratio, Jul-Sep", "Ratio, Oct-Dec", "Ratio, Mar-May", "Ratio, year", "Deviation, Apr-Jun", "Deviation, Mar-May", "Deviation, year", "Xayaburi, Apr-Jun (GWh)", "Nam Ngum 2, Apr-Jun (GWh)", "Inflow to Nam Ngum 2, Apr-Jun (Mm3)"],
      [prow(y) for y in peakq])
table("table_season.tex", "p{1.6cm}rrrrrrr", ["Quarter", "Generation and imports (GW)", "Own renewables (GW)", "Other imports (GW)", "Hongsa (GW)", "Needed from other plants, before other imports (GW)", "Same, after (GW)", "Coal in imports (%)"],
      [[k[:4] + " " + k[4:], *(f"{v[n]:.2f}" for n in ("total", "domestic", "other", "hongsa", "before", "after")), f"{v['coal_pct']:.0f}"] for k, v in fit.items()])
table("table_egat.tex", "p{0.9cm}p{2.2cm}p{1.8cm}p{2.1cm}p{2.1cm}p{2.4cm}p{1.9cm}p{2.6cm}",
      ["Year", "Lao hydropower contracted, year end (MW)", "All imports (GWh)", "From Lao PDR (GWh)", "Hongsa net output (GWh)", "Imports other than coal, minimum (TWh)", "Same, share of imports (%)", "Same, relative to contracted hydropower capacity (%)"],
      [[a["year"], f"{a['hydro_mw']:,.0f}", f"{a['imports']:,.0f}", dash(LAO_BUY.get(a["year"]), ",.0f"),
        f"{a['hongsa']:,.0f}", f"{a['other']:.1f}", f"{a['other_pct']:.1f}", dash(a["cf"], ".1f")] for a in annual])

# how much of each grid-to-grid line the recorded trade would fill
use = {}
for r in read("link_use.csv"):
    use.setdefault((r["connection"], r["flow"]), {})[r["year"]] = float(r["gwh"])
use[TL, "Sales to Lao PDR"] = {y["year"]: y["lao_sale"] for y in Y}
use[TH, "Both directions, EGAT"] = {y["year"]: y["my"] for y in Y}
YRS = ("2019", "2020", "2021", "2022", "2023", "2024")
use_pct = {k: {y: 100 * v / (base[k[0]] * (8784 if int(y) % 4 == 0 else 8760) / 1000) for y, v in d.items()} for k, d in use.items()}
order = sorted(use, key=lambda k: -max(use_pct[k].values()))
table("table_use.tex", "p{4.4cm}p{3.6cm}p{1.1cm}" + "p{0.95cm}" * 6, ["Link", "Recorded flow", "MW", *YRS],
      [[k[0].replace("Peninsular Malaysia", "P. Malaysia"), k[1], f"{base[k[0]]:,.0f}", *(f"{use_pct[k][y]:.1f}" if y in use_pct[k] else "-" for y in YRS)] for k in order])
(OUT / "link_use.json").write_text(json.dumps({" | ".join(k): v for k, v in use_pct.items()}, indent=1))

table("table_bridge.tex", "p{3.9cm}p{1.1cm}p{2.7cm}",
      ["Step", "MW", "Nature"],
      [[n, f"{v:,.0f}", c] for n, v, c in bridge]
      + [["Sum", f"{bridge_sum:,.0f}", "-"], ["APAEC total for 2025", f"{totals['apaec']:,.0f}", "-"],
         ["Not assigned", f"{totals['apaec'] - bridge_sum:,.0f}", "-"],
         ["Not included: Monsoon wind farm", "600", "2025; would overshoot"], ["Not included: Singapore upgrade", f"{SGX:,.0f}", "2022; would overshoot"]])

table("table_plants.tex", "p{3.6cm}p{1.3cm}p{1.3cm}p{1.3cm}",
      ["Plants in Lao PDR (MW)", "To Thailand", "To Vietnam", "Both"],
      [["Hydropower", f"{hydro:,.0f}", f"{vn['hydro']:,.0f}", f"{hydro + vn['hydro']:,.0f}"],
       ["Wind", "-", f"{vn['wind']:,.0f}", f"{vn['wind']:,.0f}"],
       ["Coal", f"{coal:,.0f}", "-", f"{coal:,.0f}"],
       ["All", f"{hydro + coal:,.0f}", f"{vn['total']:,.0f}", f"{vn['all']:,.0f}"],
       ["Number of plants", str(len(con)), str(vn["n"]), str(len(con) + vn["n"])],
       ["Masterplan entry, 2020", f"{status2020[TL]:,.0f}", f"{status2020[LV]:,.0f}", f"{L20:,.0f}"],
       ["Plants connected in 2020", f"{EGAT2020:,.0f}", f"{vn['early']:,.0f}", f"{EGAT2020 + vn['early']:,.0f}"]])

table("table_sensitivity.tex", "p{2.0cm}p{8.6cm}p{2.0cm}p{2.6cm}",
      ["Member state", "Case", "Import links / installed (%)", "Above 15 percent?"],
      [["Cambodia", "Printed value", f"{kh['ratio']:.1f}", "Yes"],
       ["Cambodia", "Ember's installed capacity as denominator", f"{kh['ratio_ember']:.1f}", "Yes, narrowly"],
       ["Cambodia", "Without the disputed link to Lao PDR", f"{kh_nolc['ratio']:.1f}", "No"],
       ["Cambodia", "Regulator's import capacity and generation total", f"{kh_reg_ratio:.1f}", "Yes, narrowly"],
       ["Cambodia", "Same, import capacity cut to the ACE line figures", f"{kh_noexcess_ratio:.1f}", "No"],
       ["Lao PDR", "Printed value", f"{M0['Lao PDR']['ratio']:.1f}", "No"],
       ["Lao PDR", "Export capacity left out, 2020 excess on two borders", f"{lao_dom_ratio_low:.1f}", "No"],
       ["Lao PDR", "Export capacity left out, plants listed for Thailand and Vietnam", f"{lao_dom_ratio:.1f}", "Yes"]])

table("table_coverage.tex", "p{2.1cm}p{2.6cm}p{1.5cm}p{1.8cm}p{1.8cm}p{2.0cm}p{1.8cm}",
      ["Member state", "2024 grid-to-grid / scenario MW", "2024 (%)", "2024, SG 1,000 (%)", "2020, same borders (%)",
       "Combined 2020 (%)", "2024, Lao borders held, all borders (%)"],
      [[m["state"], f"{m['matched']:,.0f} / {m['required_matched']:,.0f}", f"{m['cov_m']:.1f}", f"{m['cov_m_up']:.1f}",
        f"{m['cov_m20']:.1f}", f"{m['cov20']:.1f}",
        f"{m['cov_held']:.1f}"] for m in members])

trade_states = ["Thailand", "Lao PDR", "Vietnam", "Cambodia", "Malaysia", "Indonesia", "Myanmar", "Singapore"]
M = {m["state"]: m for m in members}
table("table_trade.tex", "p{1.8cm}p{1.5cm}p{1.8cm}p{1.9cm}p{1.8cm}p{1.5cm}p{2.2cm}p{1.9cm}",
      ["Member state", "Direction tested", "Grid-to-grid MW, that direction", "Most it could carry (TWh a year)",
       "Net imports 2024 (TWh)", "Net trade / maximum", "Maximum, combined 2020, either direction (TWh)",
       "National source, imports (TWh)"],
      [[s, M[s]["direction"], f"{M[s]['tested_mw']:,.0f}", f"{M[s]['max_twh']:.2f}", f"{M[s]['net_imports']:.2f}",
        small(abs(M[s]['net_imports']) / M[s]['max_twh']) if M[s]["max_twh"] else "no link",
        f"{M[s]['max_twh20']:.1f}", f"{nat_twh[s]:.2f}" if s in nat_twh else "-"] for s in trade_states])

NAT = [[m["state"], f"{m['total']:.2f}", small(m['renewables']), small(m['solar_wind']), f"{m['ratio']:.1f}",
        f"{m['ratio_re']:.1f}", f"{m['ratio_re_x']:.1f}", f"{m['ratio_vre']:,.1f}"] for m in members]
table("table_national_full.tex", "p{2.3cm}p{1.6cm}p{1.6cm}p{1.6cm}p{1.8cm}p{1.8cm}p{2.0cm}p{1.8cm}",
      ["Member state", "Installed GW", "Renew. GW", "Solar+wind GW", "Import links / installed (%)",
       "Export links / renew. (%)", "Two-way links / renew. (%)", "Export links / solar+wind (%)"], NAT)
table("table_national.tex", "p{3.0cm}p{2.2cm}p{2.2cm}p{3.4cm}p{3.4cm}",
      ["Member state", "Installed GW", "Renew. GW", "Import links / installed (%)", "Export links / renew. (%)"],
      [[r[0], r[1], r[2], r[4], r[5]] for r in NAT])

Q24 = [d for k, d in season.items() if k[:4] == "2024"]
qr = lambda k: "Q1-Q4: " + ", ".join(f"{d[k]:.1f}" for d in Q24)
table("table_template.tex", "p{1.6cm}p{0.95cm}p{1.65cm}p{1.45cm}p{1.2cm}p{1.6cm}p{0.95cm}p{1.45cm}p{1.35cm}p{1.65cm}p{1.2cm}",
      ["Link", "Scope", "Category", "Arrangement", "Direction", "Fuel", "MW", "Rating basis", "Status", "Energy in the year, and by quarter (TWh)", "Source, date"],
      [["Peninsular - Singapore", "Cross-border", "Grid-to-grid", "Exchange", "Both ways", "System mix", "about 1,000", "Not stated; N-1 doubt at 1,050", "Upgraded Aug 2022", "Total not published; 0.27 under LTMS-PIP phase 1, 2022-2024", "EMA 2022; ACE 2024, 2025; AIMS III 2021"],
       ["Thailand - Peninsular", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", "300 HVDC; 80 HVAC", "Line capacity", "Existing, 2002 and 1980; HVDC expiry 2027", f"{egat['my_flow'] / 1000:.2f}, both ways, 2024", "ACE 2024; EGAT 2025"],
       ["Sarawak - West Kalimantan", "Cross-border", "Grid-to-grid", "Exchange", "Export from Sarawak described", "Hydropower (BIMP-EAGA)", "230", "Contractual export ceiling", "Existing, 2015", "0.82 exported, 2022", "ACE 2024; ST 2025; BIMP 2026"],
       ["Thailand - Lao PDR", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", f"{base[TL]:,.0f}", "Line capacity; N-1 is 700", "Existing, 1968-2020", "Not reported separately", "ACE 2024"],
       ["Thailand - Lao PDR", "Cross-border", "Generation-to-grid", "Purchase", "Into Thailand", "Hydropower", f"{hydro:,.0f}", "Contracted capacity", "8 plants, existing", f"Not separable by line; border total at least {years[-1]['hydro']:.1f}, 2024; {qr('other')}*", "EGAT 2025; Banpu Power 2026"],
       ["Thailand - Lao PDR", "Cross-border", "Generation-to-grid", "Purchase", "Into Thailand", "Coal", f"{coal:,.0f}", "Contracted capacity", "1 plant, existing", f"At most {years[-1]['hongsa']:.1f}, 2024; {qr('hongsa')}", "EGAT 2025; Banpu Power 2026"],
       ["Lao PDR - Cambodia", "Cross-border", "Grid-to-grid; differs in AIMS III", "Purchase", "Into Cambodia", "System mix or hydropower; disputed", f"{base[LC]:,.0f}", "Maximum capacity", "Existing, 2019", "0.006 booked as imports, 2024", "ACE 2024; AIMS III 2021; EAC 2025"],
       ["Sarawak - Sabah", "Domestic", "Grid-to-grid", "Purchase", "Into Sabah", "System mix", "up to 50", "Not stated", "In use since Dec 2025", "Not yet published", "BIMP 2026"]])

# ------------------------------------------------ Figure 1: import links relative to installed capacity
nat_show = sorted([m for m in members if m["mw24"] or m["mw20"]], key=lambda m: max(m["ratio"], m["ratio20"]))
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.1), gridspec_kw=dict(width_ratios=(1, 1.5)))
ax = axes[0]
QN = ("Q1", "Q2", "Q3", "Q4")
for n, color, label, dy in (("other", "#2a78d6", "Imports other than coal", 7), ("total", "#52514e", "Generation and imports", 7), ("domestic", "#1baf7a", "Thailand's own renewables", -12)):
    v = [profile[n][q] for q in QN]
    ax.plot(QN, v, color=color, linewidth=2, marker="o", markersize=4.5, label=label)
    if n == "other":
        for q, x_ in zip(QN, v):
            ax.annotate(f"{x_:.0f}", (q, x_), xytext=(0, dy if q not in ("Q1", "Q2") else -13), textcoords="offset points", ha="center", fontsize=7.5, color="#1a1a1a")
ax.set_title("(a) Average season, year = 100", fontsize=9, loc="left")
ax.set_ylim(55, 185)
ax.legend(fontsize=7.5, frameon=False, loc="upper left")
ax = axes[1]
for i_, (k, color, lab) in enumerate((("year", "#8a8880", "Whole year"), ("Q2", "#2a78d6", "April to June"), ("mam", "#86b6ef", "March to May"))):
    v = [devs[k][y] for y in Y6]
    bars = ax.bar([j + (i_ - 1) * 0.27 for j in range(6)], v, width=0.25, color=color, label=lab)
    for b_, x_ in zip(bars, v):
        ax.annotate(f"{x_:+.0f}".replace("+0", "0").replace("-0", "0").replace("-", "\u2212"), (b_.get_x() + b_.get_width() / 2, x_), xytext=(0, 3 if round(x_) >= 0 else -9.5), textcoords="offset points", ha="center", fontsize=7, color="#1a1a1a")
ax.axhline(0, color="#52514e", linewidth=0.8)
ax.set_xticks(range(6), Y6)
ax.set_ylim(-38, 38)
ax.legend(fontsize=7.5, frameon=False, loc="lower left", ncols=1)
ax.set_title("(b) Ratio to capacity, deviation from the other years, %", fontsize=9, loc="left")
for ax in axes:
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8, length=0)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.6)
    ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(FIG / "fig_season.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_season.png", dpi=400, bbox_inches="tight")
plt.close(fig)

fig, ax = plt.subplots(figsize=(6.3, 3.4))
for k, offset, color, label in (("ratio", 0.2, "#2166ac", "2024 grid-to-grid import links"),
                                ("ratio20", -0.2, "#b2182b", "2020 status table as published, either direction")):
    bars = ax.barh([i + offset for i in range(len(nat_show))], [m[k] for m in nat_show], height=0.38, color=color, label=label)
    ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=6.5)
lao_i = [m["state"] for m in nat_show].index("Lao PDR")
ax.plot(lao_dom_ratio, lao_i + 0.2, "D", color="#2166ac", markersize=5, linestyle="none",
        label="Lao PDR, 2024, without export-only capacity (upper estimate)")
ax.plot(lao_dom_ratio_low, lao_i + 0.2, "D", color="white", markeredgecolor="#2166ac", markersize=5, linestyle="none",
        label="Same (lower estimate, 13.2)")
ax.text(lao_dom_ratio + 1, lao_i + 0.2, f"{lao_dom_ratio:.1f}", va="center", fontsize=6.5)
ax.axvline(15, color="0.3", linestyle="--", linewidth=0.8, label="EU 15 percent target")
ax.set_yticks(range(len(nat_show)))
ax.set_yticklabels([m["state"] for m in nat_show], fontsize=8)
ax.set_xlabel("Capacity relative to installed generation capacity (%)", fontsize=8)
ax.tick_params(axis="x", labelsize=8)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=7, frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "fig_national_ratios.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_national_ratios.png", dpi=400, bbox_inches="tight")

# ------------------------------------------------ Figure 2: every member state's regional share under three rules
show = sorted([m for m in members if m["mw24"] or m["mw20"]], key=lambda m: m["e24"])
fig, ax = plt.subplots(figsize=(6.3, 3.6))
for k, offset, color, label in (("e24", 0.27, "#2166ac", "2024 grid-to-grid table"),
                                ("ex", 0.0, "#92c5de", "2024, energy-exchange links only"),
                                ("e20", -0.27, "#b2182b", "2020 status table (all categories)")):
    bars = ax.barh([i + offset for i in range(len(show))], [m[k] for m in show], height=0.27, color=color, label=label)
    ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=6.5)
ax.set_yticks(range(len(show)))
ax.set_yticklabels([m["state"] for m in show], fontsize=8)
ax.set_xlabel("Share of regional existing capacity, endpoint credit (%)", fontsize=8)
ax.tick_params(axis="x", labelsize=8)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=7.5, frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig(FIG / "fig_state_shares.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_state_shares.png", dpi=400, bbox_inches="tight")

for k in ("kh_eac_excess", "kh_noexcess_ratio", "lao_dom_ratio_low", "lao_dom_ratio", "lao_dedicated", "kh_dom_ratio", "kh_dom_combined", "link_max_twh", "kh_gap", "above15_ace", "above30_ace", "new_share_lc", "nat_twh", "nat_mw", "kh_reg_ratio", "th_reg_times", "restated22", "restated22_progress", "drop25", "drop40", "lao_gap25", "kh_nolc", "lao_nolc_ratio_re", "th_n1_ratio", "my_swk_import", "changed", "new_share", "new_share_sg", "additions_needed", "above15_ember", "th_n1_twh", "tz_total", "tz_cross", "map_clean", "converter_share", "vietnam_re_share", "malaysia_official_gw", "required", "progress", "cross2040", "cross2040_matched", "cov2040", "above30", "above30x", "above15", "grids", "steps", "comparisons", "combined_growth",
          "gentie_growth", "gentie_growth_mw", "combined_growth_mw"):
    print(k, results[k])
for m in members:
    print(m["state"], {k: (None if m[k] is None else round(m[k], 2)) for k in ("cov_m", "cov_m20", "cov_nolc", "cov20", "ratio", "ratio20", "ratio_re", "ratio_re_up", "ratio_re_x", "ratio20_re", "ratio_vre", "ratio_ember", "ratio_ace", "ratio_re_ace", "tested_mw", "renewables", "total", "max_twh", "net_imports")})
