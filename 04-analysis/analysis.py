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
INF = "Like for like (inferred)"
progress = [
    ("Renewable scenario, two Lao PDR borders left out", M_E, M_R, INF, True),
    ("Same, two Lao PDR borders kept at present grid-to-grid", T24, restated, INF, True),
    ("First case, Lao PDR-Cambodia also left out (lowest)", M_E - base[LC], M_R - lc_req, INF, True),
    ("First case, Thailand-Myanmar also left out", M_E, M_R - mm_req, INF, True),
    ("Second case, Thailand-Myanmar left out, Vietnam-Cambodia at 400 MW (highest)", T24 + VCX, restated - mm_req, INF, True),
    ("Optimum Case, two Lao PDR borders left out", M_E, opt_req, INF, True),
    ("Base Case, two Lao PDR borders left out", M_E, pdp_req, INF, True),
    ("ACE's own 2040 column, all cross-border links", T24, ace2040, "Grid-to-grid as printed", True),
    ("2020 table, two Lao PDR borders left out", T20 - L20, M_R, INF, False),
    ("2020 table as published, all borders", T20, required, "Mainly export plants", False),
    ("2024 table, all borders", T24, required, "Mismatched", True),
    ("APAEC 2025 total, all borders", totals["apaec"], required, "Not verifiable", False),
]


# How much of the 2024-2020 difference on the matched borders is new construction
dates = read("link_dates_2024.csv")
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
            coal_max=coal * HOURS / 1e6, hydro_min=lao_buy / 1000 - coal * HOURS / 1e6,
            hydro_min_share=100 * (1 - coal * HOURS / 1000 / lao_buy),
            hydro_over_g2g=hydro / base[TL],
            hydro_min2=(lao_buy - g2g_max) / 1000 - coal * HOURS / 1e6,
            hydro_min2_share=100 * ((lao_buy - g2g_max) - coal * HOURS / 1000) / lao_buy,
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

# four years of EGAT trade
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
                      hydro=(b - coal * h) / 1000, hydro_pct=100 * (1 - coal * h / b),
                      hydro2_pct=100 * (1 - (coal + base[TL]) * h / b),
                      my=my, my_use=100 * my / (base[TH] * h), kh=d["sale", "Cambodia"],
                      kh_use=100 * d["sale", "Cambodia"] / (base["Thailand - Cambodia"] * h)))
assert years[-1]["buy"] == lao_buy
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

results = dict(
    base=B, half=B / 2, upgraded=share(upgraded), sg1000=share(sg1000), status2020=share(status2020),
    status2020_half=share(status2020) / 2, malaysia_exchange=share(exchange), tl_n1=tl_n1,
    malaysia_mw=[m_base, m_up, m_2020], exchange_mw=sum(exchange.values()),
    purchase_mw=T24 - sum(exchange.values()), totals=[T24, sum(upgraded.values()), T20],
    required=required, lao_borders=lao_borders, restated=restated,
    progress=[(n, v, d, 100 * v / d, 100 * (v + SGX) / d if u else None, c) for n, v, d, c, u in progress],
    combos=combos, over_half=len(over_half), matched_part=100 * M_R / required,
    combo_range=[min(c['pct'] for c in combos), max(c['pct'] for c in combos)], vn=vn, opt_req=opt_req, egat=egat,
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
    lao_hydro_share=100 * hydro / (M0["Lao PDR"]["renewables"] * 1000),
    hydro23=[buy23 - coal * 8.76 / 1000, 100 * (1 - coal * 8.76 / 1000 / buy23),
             buy23 - (coal + base[TL]) * 8.76 / 1000, 100 * (1 - (coal + base[TL]) * 8.76 / 1000 / buy23)],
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
        ("Sarawak - West Kalimantan", "Labelled exchange", "Existing (2015); described as export of up to 230", "ACE 2021, 2024")]:
    link_rows.append([name, f"{status2020[name]:,.0f}", f"{base[name]:,.0f}",
                      f"{mw(p[name], 'ongoing_to_2024_mw_low'):,.0f}" if p[name]["ongoing_to_2024_mw_low"] else "-",
                      arrangement, status, source])
link_rows.append(["Total", f"{m_2020:,.0f}", f"{m_base:,.0f}", f"{m_up - m_base:,.0f}", "-", "-", "-"])
table("table_links.tex", "p{2.4cm}p{1.3cm}p{1.3cm}p{1.3cm}p{1.75cm}p{4.3cm}p{1.8cm}",
      ["Link", "2020 (AIMS III)", "2024 existing (ACE)", "2024 ongoing (ACE)", "Arrangement", "Status", "Source"],
      link_rows)

table("table_reconcile.tex", "p{2.6cm}rrp{1.9cm}",
      ["Column", "Printed", "Sum of cells", "Difference"], reconcile)

table("table_progress.tex", "p{5.4cm}p{1.6cm}p{1.8cm}p{2.4cm}p{2.4cm}p{2.4cm}",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Progress, Singapore link at 525 MW (%)",
       "Progress, Singapore link at 1,000 MW (%)", "Comparison"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}", f"{100 * (v + SGX) / d:.1f}" if u else "-", c]
       for n, v, d, c, u in progress])

shown = [x for x in missing_rows if x[3] > 100]
rest = [x for x in missing_rows if 0 < x[3] <= 100]
table("table_missing.tex", "p{4.6cm}p{2.0cm}p{2.0cm}p{1.8cm}p{2.0cm}p{2.6cm}",
      ["Link", "Renewable scenario, 2025", "Existing, with Singapore upgrade", "Missing", "Base Case, 2025", "Future capacity in ACE's 2024 table"],
      [[n.replace("Sumatera", "Sumatra"), *(f"{v:,.0f}" for v in (a, b, c, d)), z] for n, a, b, c, d, z in shown]
      + [["Other links (" + str(len(rest)) + ")", *(f"{sum(x[i] for x in rest):,.0f}" for i in (1, 2, 3, 4)), "-"],
         ["Links with nothing missing (" + str(len(missing_rows) - len(shown) - len(rest)) + ")", *(f"{sum(x[i] for x in missing_rows if x[3] == 0):,.0f}" for i in (1, 2, 3, 4)), "-"],
         ["Total", *(f"{sum(x[i] for x in missing_rows):,.0f}" for i in (1, 2, 3, 4)), "-"]])

Y = years
table("table_egat.tex", "p{3.3cm}p{0.95cm}p{0.95cm}p{0.95cm}p{0.95cm}",
      ["Border and flow"] + [y["year"] for y in Y],
      [["Bought from Lao PDR (GWh)"] + [f"{y['buy']:,.0f}" for y in Y],
       ["- times the most 955 MW could carry"] + [f"{y['times']:.1f}" for y in Y],
       ["- use of contracted capacity (%)"] + [f"{y['use']:.1f}" for y in Y],
       ["- least hydropower (TWh)"] + [f"{y['hydro']:.1f}" for y in Y],
       ["- same, share of purchases (%)"] + [f"{y['hydro_pct']:.1f}" for y in Y]])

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
      [["Cambodia", "Table 10 value", f"{kh['ratio']:.1f}", "Yes"],
       ["Cambodia", "Ember's installed capacity as denominator", f"{kh['ratio_ember']:.1f}", "Yes, narrowly"],
       ["Cambodia", "Without the disputed link to Lao PDR", f"{kh_nolc['ratio']:.1f}", "No"],
       ["Cambodia", "Regulator's import capacity and generation total", f"{kh_reg_ratio:.1f}", "Yes, narrowly"],
       ["Cambodia", "Same, import capacity cut to the ACE line figures", f"{kh_noexcess_ratio:.1f}", "No"],
       ["Lao PDR", "Table 10 value", f"{M0['Lao PDR']['ratio']:.1f}", "No"],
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

table("table_national.tex", "p{2.3cm}p{1.6cm}p{1.6cm}p{1.6cm}p{1.8cm}p{1.8cm}p{2.0cm}p{1.8cm}",
      ["Member state", "Installed GW", "Renew. GW", "Solar+wind GW", "Import links / installed (%)",
       "Export links / renew. (%)", "Two-way links / renew. (%)", "Export links / solar+wind (%)"],
      [[m["state"], f"{m['total']:.2f}", small(m['renewables']), small(m['solar_wind']), f"{m['ratio']:.1f}",
        f"{m['ratio_re']:.1f}", f"{m['ratio_re_x']:.1f}", f"{m['ratio_vre']:,.1f}"] for m in members])

table("table_matrix.tex", "p{5.6cm}p{2.2cm}rrrp{3.8cm}",
      ["Basis", "Category", "Malaysia MW", "Total MW", "Share (%)", "Comparison"],
      [[a, b, f"{n:,.0f}", f"{d:,.0f}", f"{100 * n / d:.1f}", c] for a, b, n, d, c in comparisons])

table("table_template.tex", "p{1.7cm}p{1.15cm}p{1.6cm}p{1.75cm}p{1.2cm}p{1.6cm}p{0.95cm}p{1.6cm}p{1.45cm}p{1.45cm}",
      ["Link", "Scope", "Category", "Arrangement", "Direction", "Fuel", "MW", "Rating basis", "Status", "Source, date"],
      [["Peninsular - Singapore", "Cross-border", "Grid-to-grid", "Exchange", "Both ways", "System mix", "about 1,000", "Not stated; N-1 doubt at 1,050", "Upgraded Aug 2022", "EMA Oct 2022; ACE 2025; AIMS III 2021; ACE Sep 2024 (as 525 + 525)"],
       ["Thailand - Peninsular, HVAC", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", "80", "Line capacity", "Existing, 1980", "ACE Sep 2024"],
       ["Thailand - Peninsular, HVDC", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", "300", "Line capacity", "Existing, 2002; expiry 2027", "ACE Sep 2024"],
       ["Sarawak - West Kalimantan", "Cross-border", "Grid-to-grid", "Exchange", "Export from Sarawak described", "System mix", "230", "Contractual export ceiling", "Existing, 2015", "ACE Sep 2024"],
       ["Thailand - Lao PDR", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", f"{base[TL]:,.0f}", "Line capacity; N-1 is 700", "Existing, 1968-2020", "ACE Sep 2024"],
       ["Thailand - Lao PDR", "Cross-border", "Generation-to-grid", "Purchase", "Into Thailand", "Hydropower", f"{hydro:,.0f}", "Contracted capacity", "8 plants, existing", "EGAT 2025"],
       ["Thailand - Lao PDR", "Cross-border", "Generation-to-grid", "Purchase", "Into Thailand", "Coal", f"{coal:,.0f}", "Contracted capacity", "1 plant, existing", "EGAT 2025"],
       ["Lao PDR - Cambodia", "Cross-border", "Grid-to-grid; differs in AIMS III", "Purchase", "Into Cambodia", "System mix", f"{base[LC]:,.0f}", "Maximum capacity", "Existing, 2019", "ACE Sep 2024; AIMS III 2021"],
       ["Sarawak - Sabah", "Domestic", "Grid-to-grid", "Purchase", "Into Sabah", "System mix", "up to 50", "Contractual", "In use since Dec 2025", "BIMP 2026"]])

# ------------------------------------------------ Figure 1: import links relative to installed capacity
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
