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

# ------------------------------------------------ what lies behind ACE's jump from 2.8 to 13.1 GW
up26 = {r["connection"]: float(r["existing_mw"]) for r in read("ace_updates_2026_existing.csv")}      # APG Updates 2026, table
lines26 = read("ace_profiles_2026_lines.csv")                                                        # Project Profiles 2026, existing lines
prof26 = {}
for r in lines26:
    prof26[r["connection"]] = prof26.get(r["connection"], 0) + float(r["mw"])
T26, P26 = sum(up26.values()), sum(prof26.values())
assert T26 == 13144 and round((T26 - T24) / 1000, 2) == 10.27 and P26 == 7158     # ACE prints 13.1 GW and a rise of 10.27 GW
assert set(up26) == set(prof26) == set(base) | {LV}
year = lambda r: int(r["commercial_operation"][:4])
vnl = [r for r in lines26 if r["connection"] == LV]
assert sum(float(r["mw"]) for r in vnl) == up26[LV]
vdate = lambda f: sum(float(r["mw"]) for r in vnl if f(year(r)))
GEN24 = 5934.9                                              # generation-to-grid, Thailand-Lao PDR, ACE Project Profiles 2024 p. 21
assert abs(GEN24 - (hydro + coal)) < 0.05
pv = next(float(r["mw"]) for r in lines26 if r["line"] == "Ban Hat - Preah Vihear")
# service dates of the Vietnam lines: ACE's year, corrected where the Vietnamese utility or the owner reports otherwise
vd = {r["line"]: r for r in read("vietnam_line_dates.csv")}
assert set(vd) == {r["line"] for r in vnl}
after = lambda r: vd[r["line"]]["after_2024_table"] == "yes"
WIND = ("Monsoon - Thanh My", "Truong Son - Do Luong", "Savan 1 - Lao Bao")
vsum = lambda f: sum(float(r["mw"]) for r in vnl if f(r))
parts = [("Export capacity on the Thai border that ACE already reported in 2024", GEN24, "old"),
         ("Vietnam lines in service by 2023", vsum(lambda r: not after(r)), "old"),
         ("Lao PDR-Cambodia line dated 2017", pv, "old"),
         ("New values for lines dated 2009 and 2019", up26[LC] - base[LC] - pv + up26[VC] - base[VC], "value"),
         ("Vietnam lines for hydropower, in service after the 2024 table", vsum(lambda r: after(r) and r["line"] not in WIND), "new"),
         ("Vietnam lines for wind farms, in service after the 2024 table", vsum(lambda r: after(r) and r["line"] in WIND), "new"),
         ("Excess of the 2020 masterplan entry over EGAT contracts, carried over", up26[TL] - base[TL] - GEN24, "rest")]
RISE = T26 - T24
assert abs(sum(v for _, v, _ in parts) - RISE) < 1e-6
kind = {k: sum(v for _, v, c in parts if c == k) for k in ("old", "value", "new", "rest")}
assert kind["new"] == 2300                                  # equals the remark in Updates 2026: "2300 MW completed between 2024 and 2026"
# the same tables with the export lines on the two borders taken out, 955 MW of grid-to-grid lines kept
gen26 = up26[TL] - base[TL] + up26[LV]
like26 = {**up26, TL: base[TL]}
del like26[LV]
s26, sp26, sl26 = by_state(up26), by_state(prof26), by_state(like26)
# import-capable capacity on the 2026 table: exchange both ways, purchases to the buyer
imp26 = dict(imp)
for buyer, add in (("Thailand", up26[TL] - base[TL]), ("Vietnam", up26[LV]), ("Cambodia", up26[LC] - base[LC] + up26[VC] - base[VC])):
    imp26[buyer] = imp26.get(buyer, 0.0) + add
# against the masterplan's renewable scenario for 2025: all cross-border links, and the two Lao borders apart
pw = {r["line"]: r for r in read("vietnam_lines_plants.csv")}
assert set(pw) == {r["line"] for r in vnl}
listed = [r for r in vnl if pw[r["line"]]["status"] == "operating"]
state_rows = []
for s in ("Thailand", "Lao PDR", "Malaysia", "Cambodia", "Singapore", "Indonesia", "Vietnam", "Myanmar"):
    g = ember[s]["total"]
    state_rows.append(dict(state=s, mw24=s24[s], sh24=100 * s24[s] / T24, mw26=s26[s], sh26=100 * s26[s] / T26,
                           like=100 * sl26[s] / sum(like26.values()), r24=100 * imp.get(s, 0.0) / g, r26=100 * imp26.get(s, 0.0) / g))
rank = lambda k, s: sorted(state_rows, key=lambda r: -r[k]).index(next(r for r in state_rows if r["state"] == s)) + 1
MY = lambda d: 100 * malaysia(d) / sum(d.values())
split_first = MY({**base, TL: up26[TL], LV: up26[LV]})        # category first, then the revised values
effects = [("2024 table", B, "Base"),
           ("Updates 2026, as published", MY(up26), "Category and date"),
           ("Updates 2026, export lines on two borders removed", MY(like26), "Date and rating"),
           ("Project Profiles 2026, sum of existing lines", MY(prof26), "Category and date"),
           ("Masterplan table, 2020", share(status2020), "Category and date"),
           ("Singapore link at 1,000 MW", share(sg1000), "Rating"),
           ("Energy-exchange links only", share(exchange), "Arrangement"),
           ("Each link split between its two ends", B / 2, "Attribution")]
editions = dict(T26=T26, P26=P26, rise=RISE, parts=parts, kind=kind, pct={k: 100 * v / RISE for k, v in kind.items()}, gen26=gen26, like=sum(like26.values()),
                same_day_gap=T26 - P26, vn_lines=up26[LV], vn_to_2025=vdate(lambda y: y <= 2025), vn_24_26=vdate(lambda y: y >= 2024),
                listed_line=sum(float(r["mw"]) for r in listed), listed_plant=sum(float(pw[r["line"]]["plant_mw"]) for r in listed),
                states=state_rows, my_rank=[rank("sh24", "Malaysia"), rank("sh26", "Malaysia")], effects=effects, split_first=split_first,
                cat_points=[MY(like26) - MY(up26), B - split_first], total_points=B - MY(up26), half26=MY(up26) / 2,
                prog=dict(all24=100 * T24 / required, all26=100 * T26 / required, lao=100 * (up26[TL] + up26[LV]) / lao_borders, other_mw=T26 - up26[TL] - up26[LV],
                          other=100 * (T26 - up26[TL] - up26[LV]) / M_R, other24=100 * M_E / M_R, other_cap=100 * sum(min(up26.get(NAMES[r["no"]], 0), mw(r, "mw")) for r in cross if r["no"] not in ("9", "10")) / M_R, unbuilt=top3, other_req=M_R, lao_req=lao_borders),
                ceiling24=base[TL] * HOURS / 1e6, ceiling26=up26[TL] * HOURS / 1e6, coal_in_entry=100 * coal / up26[TL])
# --- how the Thai entry of 2026 is made up, the 2,300 MW remark, and like-for-like progress
nt1 = next(float(r["contracted_mw"]) for r in read("egat_neighbour_plants_2024.csv") if r["plant"] == "Nam Theun 1")
future = {r["plant"]: float(r["contracted_mw"]) for r in read("egat_neighbour_plants_2024.csv")}
assert round(status2020[TL] + nt1 + base[TL]) == up26[TL] == 6896 and round(future["Luang Prabang"] + future["Pak Lay"]) == 2163
ACE_VN_RECENT = 2300.0                                      # Updates 2026, remark: "2300 MW completed between 2024 and 2026"
like_lao = up26[TL] + up26[LV] - base[TL]                   # the scenario's Thai entry has no grid-to-grid lines either
old_export, new_export = up26[TL] - base[TL] + parts[1][1], kind["new"]
o_, m_, m1 = editions["prog"]["other_mw"], M_R, malaysia(base)
editions.update(
    nt1=nt1, recent_pct=100 * ACE_VN_RECENT / RISE, upper_pct=100 * (kind["new"] + kind["value"] + pv) / RISE,
    prog_like=dict(all=100 * (T26 - base[TL]) / required, lao=100 * like_lao / lao_borders, other_sg=100 * (o_ + SGX) / m_,
                   other_cap_sg=editions["prog"]["other_cap"] + 100 * SGX / m_, y2040=100 * T26 / R2040),
    share_old_only=100 * m1 / (T24 + old_export), share_new_only=100 * m1 / (T24 + new_export),
    share_no_old=100 * m1 / (T26 - old_export), share_no_new=100 * m1 / (T26 - new_export), scale_fall=100 * (1 - T24 / T26))
# --- the masterplan's Base Case for 2025 (national plans) on the 2026 table
out26 = {k: v for k, v in up26.items() if k not in (TL, LV)}
pc = {NAMES[k]: v for k, v in pdp.items() if k not in INTERNAL and k not in ("9", "10")}
cap = lambda d: sum(min(v, pc.get(k, 0)) for k, v in d.items())
assert pdp["9"] == mw(next(r for r in cross if r["no"] == "9"), "mw") == status2020[TL] and pdp["10"] == status2020[LV]
editions["base25"] = dict(req=pdp_req, pct=100 * sum(out26.values()) / pdp_req, pct_sg=100 * (sum(out26.values()) + SGX) / pdp_req,
                          cap=100 * cap(out26) / pdp_req, cap_sg=100 * cap({**out26, SG: out26[SG] + SGX}) / pdp_req)
editions["sep26"] = ceiling["2026SEP"]
# --- the three editions restated on one rule: each asset once, in service at the cut-off, by category and fuel
early = sum(float(r["mw"]) for r in read("thailand_lao_lines.csv") if int(r["commercial_operation"]) <= 2010)
g20 = sum(v for k, v in status2020.items() if k not in (TL, LV))
# constant ratings: every line at its value in Updates 2026, in each edition at whose date it was in service (ACE's years of operation)
fixed = {k: v for k, v in like26.items() if k != TL}
c20 = sum(v for k, v in fixed.items() if k != "Lao PDR - Myanmar")          # the line to Myanmar dates from 2022, all others from 2019 or earlier
assert next(r for r in lines26 if r["connection"] == "Lao PDR - Myanmar")["commercial_operation"] == "2022"
assert all(year(r) <= 2019 for r in lines26 if r["connection"] in fixed and r["connection"] != "Lao PDR - Myanmar")
c24 = sum(fixed.values()) + base[TL]
plant = lambda f: sum(float(pw[r["line"]]["plant_mw"]) for r in vnl if f(r))
st = {"2020": plant(lambda r: year(r) <= 2020), "2024": plant(lambda r: not after(r)), "2026": plant(lambda r: True)}   # stations to Vietnam
restate, asrated = {}, {}
# ACE names the line to Stung Treng as grid-to-grid in both editions, apart from Don Sahong's own link (2024 p. 32, 2026 p. 45)
KH = next(float(r["mw"]) for r in lines26 if r["line"].startswith("Ban Hat - Stung"))
m_ = malaysia(up26)
for out, y, (glo, ghi), th_all, vnh, vnw, m in (
        (asrated, "2020", (g20 + early, g20 + base[TL]), EGAT2020, status2020[LV], 0.0, m_2020),
        (asrated, "2024", (T24, T24), hydro + coal, parts[1][1], 0.0, m_base),
        (asrated, "2026", (sum(like26.values()),) * 2, hydro + coal, parts[1][1] + parts[4][1], parts[5][1], m_),
        (restate, "2020", (c20 + early, c20 + base[TL]), EGAT2020, status2020[LV], 0.0, m_),
        (restate, "2024", (c24, c24), hydro + coal, parts[1][1], 0.0, m_),
        (restate, "2026", (c24, c24), hydro + coal, parts[1][1] + parts[4][1], parts[5][1], m_)):
    ex = th_all + vnh + vnw
    out[y] = dict(grid=[glo, ghi], th_hydro=th_all - coal, coal=coal, vn_hydro=vnh, vn_wind=vnw, export_re=ex - coal, all=[glo + ex, ghi + ex],
                      share_grid=[100 * m / ghi, 100 * m / glo], share_all=[100 * m / (ghi + ex), 100 * m / (glo + ex)])
assert abs(restate["2026"]["all"][0] - (T26 - parts[6][1])) < 1e-6 and abs(restate["2026"]["all"][0] - asrated["2026"]["all"][0]) < 1e-6
one = lambda v: v[0] if isinstance(v, list) else v
grow = lambda d: {k: 100 * (one(d["2026"][k]) / one(d["2024"][k]) - 1) for k in ("all", "grid", "export_re")}
editions["restate"], editions["asrated"] = restate, asrated
editions["restate_growth"], editions["asrated_growth"] = grow(restate), grow(asrated)
re_st = {y: hydro + st[y] for y in ("2024", "2026")}                                                       # renewable export, stations on both borders
all_st = {y: c24 + hydro + coal + st[y] for y in ("2024", "2026")}
kh_line = KH
editions["stations"] = dict(re=re_st, new=st["2026"] - st["2024"], re_growth=100 * (re_st["2026"] / re_st["2024"] - 1), all_growth=100 * (all_st["2026"] / all_st["2024"] - 1),
                            new_hydro=plant(lambda r: after(r) and r["line"] not in WIND), vn=st)
editions["kh_moved"] = dict(line=kh_line, grid=c24 - kh_line, share=100 * m_ / (c24 - kh_line),
                            re_growth=100 * ((restate["2026"]["export_re"] + kh_line) / (restate["2024"]["export_re"] + kh_line) - 1))   # with the Cambodian line as export
# progress of 2026 against the 2025 case of two scenarios, one variant per row
x_all, x_oth, x_lao, pdp_all = T26, sum(out26.values()), like_lao, pdp_req + lao_borders
E_, Pk = editions["prog"], editions["prog_like"]
# the 2040 column of ACE's 2024 table: 700 and 625 MW on the two Lao borders, where the masterplan has 5,427 and 5,000
col40 = {NAMES[r["no"]]: mw(r, "aims3_2040_mw") for r in projects if r["no"] not in INTERNAL}
assert sum(col40.values()) == ace2040 == 13007 and (col40[TL], col40[LV]) == (700, 625)
re40 = {r["no"]: mw(r, "aims3_re_target_2040_mw") for r in read("aims3_2040_re_target.csv")}
assert (re40["9"], re40["10"]) == (5427, 5000)
o40 = ace2040 - col40[TL] - col40[LV]
cap40 = lambda d: 100 * sum(min(v, col40.get(k, 0)) for k, v in d.items()) / o40
up_sg = {**out26, SG: out26[SG] + SGX}
progress26 = [("All borders, as published", x_all, E_["all26"], 100 * x_all / pdp_all, 100 * x_all / ace2040),
              ("All borders, less 955 MW", x_all - base[TL], Pk["all"], 100 * (x_all - base[TL]) / pdp_all, None),
              ("Grid-to-grid lines only", c24, None, None, 100 * c24 / ace2040),
              ("Two Lao borders, less 955 MW", x_lao, Pk["lao"], 100 * x_lao / lao_borders, None),
              ("Other borders, as tabulated", x_oth, E_["other"], editions["base25"]["pct"], 100 * x_oth / o40),
              ("Same, lowest variant", None, E_["other_cap"], editions["base25"]["cap"], cap40(out26)),
              ("Same, highest variant", x_oth + SGX, Pk["other_sg"], editions["base25"]["pct_sg"], 100 * (x_oth + SGX) / o40)]
editions["ace2040"] = dict(total=ace2040, all26=100 * x_all / ace2040, grid=100 * c24 / ace2040, grid24=100 * T24 / ace2040)
editions["progress26"] = progress26
# Malaysia's share, two groups added in both orders (existing capacity, then new lines, and the reverse)
s0, s_old, s_new, s_both = (100 * m1 / t for t in (T24, T24 + old_export, T24 + new_export, T24 + old_export + new_export))
editions["orders"] = dict(old_first=[s0 - s_old, s_old - s_both], new_first=[s0 - s_new, s_new - s_both], old=((s0 - s_old) + (s_new - s_both)) / 2, new=((s0 - s_new) + (s_old - s_both)) / 2)
# growth of grid-to-grid capacity if some lines to Vietnam are classed as grid-to-grid
HYD4 = ("Nam Mo - Tuong Duong", "Nam Kong - Bo Y", "Nam Emoun - Dak Ooc", "Nam Sum - Nong Cong")
def g2g_growth(names):
    before = c24 + sum(float(r["mw"]) for r in vnl if r["line"] in names and not after(r))
    return 100 * sum(float(r["mw"]) for r in vnl if r["line"] in names and after(r)) / before
HYD2 = HYD4[2:]
def vn_case(names):
    b_ = c24 + sum(float(r["mw"]) for r in vnl if r["line"] in names and not after(r))
    return b_, b_ + sum(float(r["mw"]) for r in vnl if r["line"] in names and after(r))
new_kh = KH - 300                                           # the unexplained part of the line's 2026 value
NEWV = [r["line"] for r in vnl if after(r)]
cases = [("Main case: ACE's classification, lines to Vietnam as export", c24, c24),
         ("Main case, at the ratings printed in each edition", T24, c24),
         ("Cambodian line: added 395 MW taken as new", c24 - new_kh, c24),
         ("Cambodian line: export in both years", c24 - KH, c24 - KH),
         ("Cambodian line: export in 2024, grid-to-grid in 2026", c24 - KH, c24),
         ("Vietnam: all four large hydropower lines joint", *vn_case(HYD4)),
         ("Vietnam: only the two newest of these joint", *vn_case(HYD2)),
         ("Vietnam: all nine lines joint", *vn_case([r["line"] for r in vnl])),
         ("Vietnam: only the five new lines joint", *vn_case(NEWV))]
_cl = {}
for r in read("vietnam_substation_stations.csv"):
    _cl[r["substation"]] = _cl.get(r["substation"], 0.0) + float(r["mw"])
editions["clusters"] = _cl                                  # hydropower stations assigned to the substation where each line ends
editions["cases_vn_max"] = 100 * (cases[-1][2] / cases[-1][1] - 1)
_nw, _st = sum(float(r["mw"]) for r in vnl if after(r)), editions["stations"]["new"]
editions["new_station_basis"] = dict(new=_st, pct=100 * _st / (T26 - T24 - _nw + _st))
assert new_kh == 395
editions["cases"] = [dict(case=n, a=a, b=b_, growth=100 * (b_ / a - 1), my=[100 * m_ / a, 100 * m_ / b_]) for n, a, b_ in cases]
sw = {r["year"]: float(r["gwh"]) for r in read("link_use.csv") if r["connection"] == "Sarawak - West Kalimantan"}
editions["sarawak_use"] = {y: 100 * v / (230 * (8784 if int(y) % 4 == 0 else 8760) / 1000) for y, v in sw.items()}
editions["vn_as_grid"] = dict(four=g2g_growth(HYD4), all=g2g_growth([r["line"] for r in vnl]), two=g2g_growth(HYD4[2:]))
# Cambodia's import capacity as its regulator lists it, against ACE's three links
kh_cap = {r["country"]: float(r["import_capacity_mw_2024"]) for r in read("cambodia_import_capacity.csv")}
editions["kh_reg"] = dict(mw=sum(kh_cap.values()), by=kh_cap, ace=imp26["Cambodia"], ratio=100 * sum(kh_cap.values()) / ember["Cambodia"]["total"])
editions["optimum"] = dict(req=opt_req, pct=100 * x_oth / opt_req)
_s = {y["year"]: y for y in years}["2024"]["lao_sale"]
editions["sale24"] = dict(gwh=_s, pct_ceiling=100 * _s / (base[TL] * HOURS / 1000))
editions["inflow_q2"] = {r["year"]: float(r["nam_ngum_2_inflow_mcm"]) for r in read("ck_power_second_quarter.csv")}
# --- Thailand's purchases from Lao PDR by year, less the whole output of the only coal plant
lao = {y["year"]: (y["buy"], y["hongsa"]) for y in years}
mwy = {"2019": EGAT2020, "2020": EGAT2020, "2023": hydro + coal, "2024": hydro + coal, "2025": hydro + coal}
for r in read("egat_lao_2021_2022.csv"):
    lao[r["year"]] = (float(r["purchase_gwh"]), HONGSA[r["year"]] / 1000)
    mwy[r["year"]] = float(r["contracted_lao_mw"])
lao["2025"] = (t25["purchase", "Lao PDR"], HONGSA["2025"] / 1000)
fuel_years = [dict(year=y, buy=lao[y][0] / 1000, coal=lao[y][1], rest=lao[y][0] / 1000 - lao[y][1], pct=100 * (1 - lao[y][1] * 1000 / lao[y][0]), hydro_mw=mwy[y] - coal,
                   pct_high=100 * (1 - (lao[y][1] - EDL_MW * (8.784 if int(y) % 4 == 0 else 8.76) / 1000) * 1000 / lao[y][0])) for y in sorted(lao)]
assert [a["year"] for a in fuel_years] == [str(y) for y in range(2019, 2026)]
editions["fuel_years"] = fuel_years
results = dict(
    editions=editions, miss_range=miss_range, lao_dom=[lao_dom_ratio_low, lao_dom_ratio], 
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


fmt0 = lambda v: f"{v:,.0f}" if v else "-"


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
        (SG, "Exchange", "Existing. Second 525: ongoing (2020 and 2024 tables), planned HVDC (2024 profile page), about 1,000 in total (EMA, Updates 2025)", "ACE 2021, 2024, 2025, 2026; EMA 2022"),
        (TH, "Exchange", "Existing: 300 HVDC (2002; converters expected to expire 2027) and 80 HVAC (1980)", "ACE 2021, 2024"),
        ("Sarawak - West Kalimantan", "Labelled exchange", "Existing (2015 in ACE 2024; January 2016 in ACE 2026); described as export of up to 230", "ACE 2021, 2024, 2026")]:
    link_rows.append([name, f"{status2020[name]:,.0f}", f"{base[name]:,.0f}",
                      f"{mw(p[name], 'ongoing_to_2024_mw_low'):,.0f}" if p[name]["ongoing_to_2024_mw_low"] else "-", f"{up26[name]:,.0f}",
                      arrangement, status, source])
link_rows.append(["Total", f"{m_2020:,.0f}", f"{m_base:,.0f}", f"{m_up - m_base:,.0f}", f"{malaysia(up26):,.0f}", "-", "-", "-"])
table("table_links.tex", "p{2.4cm}p{1.2cm}p{1.2cm}p{1.2cm}p{1.6cm}p{1.6cm}p{4.0cm}p{1.8cm}",
      ["Link", "2020 (AIMS III)", "2024 existing (ACE)", "2024 ongoing (ACE)", "2026 (ACE, both documents)", "Arrangement", "Status", "Source"],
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
table("table_template.tex", "p{1.75cm}p{1.75cm}p{1.65cm}p{1.35cm}p{1.6cm}p{1.05cm}p{1.6cm}p{1.6cm}p{1.9cm}p{1.35cm}",
      ["Link", "Category", "Arrangement", "Direction", "Fuel", "MW", "Rating basis", "Status", "Energy in the year (TWh)", "Source, date"],
      [["Peninsular - Singapore", "Grid-to-grid", "Exchange", "Both ways", "System mix", "about 1,000", "Not stated; N-1 doubt at 1,050", "Upgraded Aug 2022", "Total not published; 0.27 under LTMS-PIP phase 1, 2022-2024", "EMA 2022; ACE 2024, 2025; AIMS III 2021"],
       ["Thailand - Peninsular", "Grid-to-grid", "Exchange", "Both ways", "System mix", "300 HVDC; 80 HVAC", "Line capacity", "Existing, 2002 and 1980; HVDC expiry 2027", f"{egat['my_flow'] / 1000:.2f}, both ways, 2024", "ACE 2024; EGAT 2025"],
       ["Sarawak - West Kalimantan", "Grid-to-grid", "Exchange", "Export from Sarawak described", "System mix", "230", "Contractual export ceiling", "Existing, 2016", "0.82 exported, 2022", "ACE 2024; ST 2025; BIMP 2026"],
       ["Thailand - Lao PDR", "Grid-to-grid", "Exchange", "Both ways", "System mix", f"{base[TL]:,.0f}", "Line capacity; N-1 is 700", "Existing, 1968-2020", f"{dict((y['year'], y) for y in years)['2024']['lao_sale'] / 1000:.2f} sold by EGAT to Lao PDR, 2024; flow to Thailand not separate", "ACE 2024, 2026"],
       ["Thailand - Lao PDR", "Generation-to-grid", "Purchase", "Into Thailand", "Hydropower", f"{hydro:,.0f}", "Contracted capacity", "8 plants, existing", f"Not separable by line; border total at least {int(years[-1]['hydro'] * 10) / 10:.1f}, 2024", "EGAT 2025; Banpu Power 2026"],
       ["Thailand - Lao PDR", "Generation-to-grid", "Purchase", "Into Thailand", "Coal", f"{coal:,.0f}", "Contracted capacity", "1 plant, existing", f"At most {years[-1]['hongsa']:.1f}, 2024", "EGAT 2025; Banpu Power 2026"],
       ["Lao PDR - Cambodia", "Grid-to-grid; differs in AIMS III", "Purchase", "Into Cambodia", "System mix or hydropower; disputed", "695 (300 in 2024)", "Transfer capacity", "Existing, 2019", "Not separable by line; imports over the border 0.065 in 2023, 0.006 in 2024", "ACE 2024, 2026; AIMS III 2021; EAC 2025"],
       ["Lao PDR - Vietnam, nine lines", "Generation-to-grid", "Purchase", "Into Vietnam", "Hydropower and wind", fmt0(editions["listed_line"]), f"Mixed; stations have {editions['listed_plant']:,.0f}", "Existing, 2013-2025", "No annual figure found; 1.7 expected from Monsoon", "ACE 2026; PECC2 2026; EVN"],
       ["Sarawak - Sabah (domestic)", "Grid-to-grid", "Purchase", "Into Sabah", "System mix", "up to 50", "Not stated", "In use since Dec 2025", "Not yet published", "BIMP 2026"]])


WHAT = {SG: "Same line (1985, replaced in 2020); the 1,000 MW of 2022 is not shown", TH: "Same lines", "Sarawak - West Kalimantan": "Same line",
        TL: "955 MW of grid-to-grid lines plus the contracted capacity of export stations", LV: "Nine export lines, in service 2013 to 2025, listed for the first time",
        VC: "Same line, dated 2009", LC: "Line of 2019 raised from 300 to 695; 115 kV line dated 2017 listed for the first time", "Thailand - Cambodia": "Same line", "Lao PDR - Myanmar": "One line, dated 2022; end points differ"}
table("table_editions.tex", "p{3.6cm}p{1.5cm}p{1.7cm}p{1.7cm}p{1.5cm}p{5.6cm}",
      ["Link", "Project table, 2024", "Project profiles, 2026", "Updates 2026", "Change", "What the sources show"],
      [[k, fmt0(base.get(k, 0)), fmt0(prof26[k]), fmt0(up26[k]), fmt0(up26[k] - base.get(k, 0)), WHAT[k]] for k in up26]
      + [["Total", fmt0(T24), fmt0(P26), fmt0(T26), fmt0(RISE), "-"]])
table("table_vietnam.tex", "p{2.9cm}p{0.8cm}p{3.9cm}p{1.1cm}p{3.7cm}p{1.2cm}p{1.5cm}",
      ["Line (ACE)", "Year (ACE)", "Service date in other records", "Line MW (ACE)", "Stations delivering there", "Station MW", "After the 2024 table"],
      [[r["line"], r["commercial_operation"], vd[r["line"]]["evidence"], fmt0(float(r["mw"])), pw[r["line"]]["plants"], fmt0(float(pw[r["line"]]["plant_mw"])), vd[r["line"]]["after_2024_table"].capitalize()] for r in vnl]
      + [["Total", "-", "-", fmt0(up26[LV]), "-", fmt0(editions["listed_plant"]), f"{kind['new']:,.0f} MW"]])
rng = lambda v, d=0: f"{v[0]:,.{d}f}" if abs(v[0] - v[1]) < 1e-9 else f"{v[0]:,.{d}f} to {v[1]:,.{d}f}"
RS = [restate[y] for y in ("2020", "2024", "2026")]
table("table_cases.tex", "p{3.5cm}p{1.05cm}p{1.05cm}p{1.1cm}",
      ["Classification", "Sep 2024 (MW)", "Sep 2026 (MW)", "Growth (%)"],
      [[c["case"], fmt0(c["a"]), fmt0(c["b"]), f"{c['growth']:.0f}"] for c in editions["cases"]])
pct_ = lambda v: "-" if v is None else f"{v:.1f}"
table("table_progress_2026.tex", "p{2.6cm}p{1.0cm}p{1.35cm}p{0.95cm}p{1.1cm}",
      ["Capacity counted", "MW", "Renewable scenario, 2025 (%)", "Base Case, 2025 (%)", "ACE's column, 2040 (%)"],
      [[n, "-" if x is None else fmt0(x), pct_(a), pct_(b), pct_(c)] for n, x, a, b, c in progress26])
table("table_restated.tex", "p{3.5cm}p{1.6cm}p{1.1cm}p{1.1cm}",
      ["Capacity in service (MW)", "Sep 2020", "Sep 2024", "Sep 2026"],
      [["Grid-to-grid lines", *(rng(r["grid"]) for r in RS)],
       ["Export, hydropower, to Thailand", *(fmt0(r["th_hydro"]) for r in RS)],
       ["Export, hydropower, to Vietnam", *(fmt0(r["vn_hydro"]) for r in RS)],
       ["Export, wind, to Vietnam", *(fmt0(r["vn_wind"]) for r in RS)],
       ["Export, coal, to Thailand", *(fmt0(r["coal"]) for r in RS)],
       ["All", *(rng(r["all"]) for r in RS)],
       ["Total in ACE's table", fmt0(T20), fmt0(T24), fmt0(T26)],
       ["Malaysia, share of grid-to-grid (%)", *(rng(r["share_grid"], 1) for r in RS)],
       ["Malaysia, share of all (%)", *(rng(r["share_all"], 1) for r in RS)]])
table("table_effects.tex", "p{4.6cm}p{1.3cm}p{1.3cm}",
      ["Choice", "Share (%)", "Change (points)"], [[n, f"{v:.1f}", "-" if n == "2024 table" else f"{v - B:+.1f}".replace("-", "$-$").replace("+", "$+$")] for n, v, k in effects])
table("table_states.tex", "p{1.8cm}p{1.7cm}p{1.6cm}p{1.8cm}p{1.6cm}p{2.7cm}p{2.5cm}p{2.3cm}",
      ["Member state", "MW, 2024 table", "Share (%)", "MW, Updates 2026", "Share (%)", "Share, 2026 without export lines on two borders (%)", "Import links / installed, 2024 table (%)", "Same, Updates 2026 (%)"],
      [[r["state"], fmt0(r["mw24"]), f"{r['sh24']:.1f}", fmt0(r["mw26"]), f"{r['sh26']:.1f}", f"{r['like']:.1f}", f"{r['r24']:.1f}", f"{r['r26']:.1f}"] for r in state_rows])

# Figure 1: from 2,870 to 13,144 MW, by what the sources show about each part
COL = {"base": "#52514e", "old": "#2a78d6", "value": "#86b6ef", "open": "#c9c6bb", "new": "#1baf7a", "rest": "#e34948"}
steps_ = [("Project table, 2024", T24, "base"), ("Thai border, export capacity\nalready reported in 2024", GEN24, "old"), ("Vietnam lines in service\nby 2023", parts[1][1], "old"),
          ("Lao PDR-Cambodia line\ndated 2017", pv, "old"), ("New values for lines\ndated 2009 and 2019", parts[3][1], "value"),
          ("New lines to Vietnam,\nhydropower", parts[4][1], "new"), ("New lines to Vietnam,\nwind", parts[5][1], "new"), ("Updates 2026", T26, "base")]
fig, ax = plt.subplots(figsize=(7.2, 3.3))
run = 0.0
for i, (n, v, c) in enumerate(steps_):
    y_ = len(steps_) - 1 - i
    left = 0 if c == "base" else run
    ax.barh(y_, v, left=left, height=0.62, color=COL[c])
    ax.text(left + v + 120, y_, f"{v:,.0f}" if c == "base" else f"+{v:,.0f}", va="center", fontsize=8, color="#1a1a1a")
    run = v if c == "base" else run + v
ax.set_yticks(range(len(steps_)), [s[0] for s in steps_][::-1], fontsize=7.5)
ax.set_xlim(0, 14900)
ax.set_xlabel("MW", fontsize=8)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=COL["old"], label="In service before the 2024 table"), Patch(color=COL["value"], label="Older lines: new value"),
                   Patch(color=COL["new"], label="In service after the 2024 table")],
          fontsize=7.5, frameon=False, loc="center left", bbox_to_anchor=(0.01, 0.46))
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(axis="x", labelsize=8)
ax.tick_params(axis="y", length=0)
ax.grid(axis="x", color="#e5e5e5", linewidth=0.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(FIG / "fig_jump.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_jump.png", dpi=400, bbox_inches="tight")
plt.close(fig)

# Figure 2: Thailand's purchases from Lao PDR, coal plant and the rest
fig, ax = plt.subplots(figsize=(4.9, 3.1))
xs = range(len(fuel_years))
ax.bar(xs, [a["rest"] for a in fuel_years], width=0.6, color="#2a78d6", edgecolor="white", linewidth=1.2, label="All other purchases")
ax.bar(xs, [a["coal"] for a in fuel_years], bottom=[a["rest"] for a in fuel_years], width=0.6, color="#8a8880", edgecolor="white", linewidth=1.2, label="Hongsa coal plant, whole output")
for x_, a in zip(xs, fuel_years):
    ax.text(x_, a["rest"] / 2, f"{a['pct']:.0f}%", ha="center", va="center", fontsize=8.5, color="white")
    ax.text(x_, a["buy"] + 0.6, f"{a['buy']:.1f}", ha="center", fontsize=8, color="#1a1a1a")
ax.set_xticks(list(xs), [f"{a['year']}\n{a['hydro_mw']:,.0f}{'*' if a['year'] in ('2019', '2022') else ''}\nMW" for a in fuel_years], fontsize=8)
ax.set_ylabel("TWh", fontsize=8)
ax.set_ylim(0, 50)
ax.legend(fontsize=7.5, frameon=False, loc="upper left", ncol=2)
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(axis="y", labelsize=8)
ax.tick_params(axis="x", length=0)
ax.grid(axis="y", color="#e5e5e5", linewidth=0.6)
ax.set_axisbelow(True)
fig.tight_layout()
fig.savefig(FIG / "fig_fuel.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_fuel.png", dpi=400, bbox_inches="tight")
plt.close(fig)

# ------------------------------------------------ national ratios, for the repository
nat_show = sorted([m for m in members if m["mw24"] or m["mw20"]], key=lambda m: max(m["ratio"], m["ratio20"]))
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
