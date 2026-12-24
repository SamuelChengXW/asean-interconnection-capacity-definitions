"""Reproduce every table, figure and headline number of the paper.

Run from anywhere:  python analysis.py
Inputs:  ../03-data/raw/*.csv   Outputs: output/, ../figures/
"""
import statistics
import csv
import json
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
progress = [
    ("2020 table; the two Lao PDR borders left out", T20 - L20, required - lao_borders, "Matched (inferred)"),
    ("2020 table; same, also without Lao PDR-Cambodia", T20 - L20 - status2020[LC], required - lao_borders - lc_req, "Matched (inferred)"),
    ("Grid-to-grid 2024; the same two borders left out", T24 - L24, required - lao_borders, "Matched"),
    ("Same, also without Lao PDR-Cambodia (disputed)", T24 - L24 - base[LC], required - lao_borders - lc_req, "Matched"),
    ("Grid-to-grid 2024; two borders left out, Singapore link at 1,000 MW", sum(sg1000.values()) - L24, required - lao_borders, "Matched"),
    ("Grid-to-grid; Lao borders held at present grid-to-grid", T24, restated, "Matched (assumed)"),
    ("Combined, 2020 status table", T20, required, "Matched (inferred)"),
    ("Grid-to-grid over the cross-border scenario, all borders", T24, required, "Mismatched"),
    ("APAEC 2025 total over the cross-border scenario, all borders", totals["apaec"], required, "Not verifiable"),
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
lao_dedicated = 5935 + status2020[LV]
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
# peak load, AIMS III country descriptions (earlier than the links)
peak_ratio = {r["member_state"]: 100 * M0[r["member_state"]]["imp"] / (float(r["peak_load_gw"]) * 1000)
              for r in read("aims3_peak_load.csv")}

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

results = dict(
    base=B, half=B / 2, upgraded=share(upgraded), sg1000=share(sg1000), status2020=share(status2020),
    status2020_half=share(status2020) / 2, malaysia_exchange=share(exchange), tl_n1=tl_n1,
    malaysia_mw=[m_base, m_up, m_2020], exchange_mw=sum(exchange.values()),
    purchase_mw=T24 - sum(exchange.values()), totals=[T24, sum(upgraded.values()), T20],
    required=required, lao_borders=lao_borders, restated=restated,
    progress=[(n, v, d, 100 * v / d, c) for n, v, d, c in progress],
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
    new_share_lc=100 * (new_mw + 100) / (additions_needed + 100),     # if the Lao PDR-Cambodia step were new
    vietnam_re_share=100 * ember["Vietnam"]["renewables"] / sum(v["renewables"] for v in ember.values()),
    lao_dom_ratio=lao_dom_ratio, lao_dedicated=lao_dedicated, kh_dom_ratio=kh_dom_ratio,
    kh_dom_combined=kh_dom_combined, link_max_twh=link_max_twh, kh_eac_excess=kh_eac_excess, kh_noexcess_ratio=kh_noexcess_ratio,
    lao_dom_ratio_low=lao_dom_ratio_low, kh_dom_noexcess_ratio=kh_dom_noexcess_ratio, peak_ratio=peak_ratio,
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

table("table_progress.tex", "p{6.6cm}rrrp{2.6cm}",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Progress (%)", "Comparison"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}", c] for n, v, d, c in progress])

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

table("table_template.tex", "p{1.9cm}p{1.1cm}p{1.6cm}p{1.75cm}p{1.2cm}p{0.95cm}p{0.95cm}p{1.6cm}p{1.45cm}p{1.45cm}",
      ["Link", "Scope", "Category", "Arrangement", "Direction", "Fuel", "MW", "Rating basis", "Status", "Source, date"],
      [["Peninsular - Singapore", "Cross-border", "Grid-to-grid", "Exchange", "Both ways", "System mix", "about 1,000", "Not stated; N-1 doubt at 1,050", "Upgraded Aug 2022", "EMA Oct 2022; ACE 2025; AIMS III 2021; ACE Sep 2024 (as 525 + 525)"],
       ["Thailand - Peninsular, HVAC", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", "80", "Line capacity", "Existing, 1980", "ACE Sep 2024"],
       ["Thailand - Peninsular, HVDC", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", "300", "Line capacity", "Existing, 2002; expiry 2027", "ACE Sep 2024"],
       ["Sarawak - West Kalimantan", "Cross-border", "Grid-to-grid", "Exchange", "Export from Sarawak described", "System mix", "230", "Contractual export ceiling", "Existing, 2015", "ACE Sep 2024"],
       ["Thailand - Lao PDR", "Cross-border", "Grid-to-grid", "Exchange", "Not stated", "System mix", f"{base[TL]:,.0f}", "Line capacity; N-1 is 700", "Existing, 1968-2020", "ACE Sep 2024"],
       ["Thailand - Lao PDR", "Cross-border", "Generation-to-grid", "Not stated", "Into Thailand", "Not stated", "about 5,935", "Not stated", "Existing", "ACE Sep 2024; direction AIMS III 2021"],
       ["Lao PDR - Cambodia", "Cross-border", "Grid-to-grid; differs in AIMS III", "Purchase", "Into Cambodia", "System mix", f"{base[LC]:,.0f}", "Maximum capacity", "Existing, 2019", "ACE Sep 2024; AIMS III 2021"],
       ["Sabah (no link)", "Cross-border", "-", "-", "-", "-", "0", "-", "None existing", "ACE Sep 2024"]])

# ------------------------------------------------ Figure 1: import links relative to installed capacity
nat_show = sorted([m for m in members if m["mw24"] or m["mw20"]], key=lambda m: max(m["ratio"], m["ratio20"]))
fig, ax = plt.subplots(figsize=(6.3, 3.4))
for k, offset, color, label in (("ratio", 0.2, "#2166ac", "2024 grid-to-grid import links"),
                                ("ratio20", -0.2, "#b2182b", "2020 status table, all categories, either direction")):
    bars = ax.barh([i + offset for i in range(len(nat_show))], [m[k] for m in nat_show], height=0.38, color=color, label=label)
    ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=6.5)
lao_i = [m["state"] for m in nat_show].index("Lao PDR")
ax.plot(lao_dom_ratio, lao_i + 0.2, "D", color="#2166ac", markersize=5, linestyle="none",
        label="Lao PDR, 2024, without export-only capacity (upper estimate)")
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

for k in ("kh_eac_excess", "kh_noexcess_ratio", "lao_dom_ratio_low", "lao_dom_ratio", "lao_dedicated", "kh_dom_ratio", "kh_dom_combined", "link_max_twh", "peak_ratio", "kh_gap", "above15_ace", "above30_ace", "new_share_lc", "nat_twh", "nat_mw", "kh_reg_ratio", "th_reg_times", "restated22", "restated22_progress", "drop25", "drop40", "lao_gap25", "kh_nolc", "lao_nolc_ratio_re", "th_n1_ratio", "my_swk_import", "changed", "new_share", "new_share_sg", "additions_needed", "above15_ember", "th_n1_twh", "tz_total", "tz_cross", "map_clean", "converter_share", "vietnam_re_share", "malaysia_official_gw", "required", "progress", "cross2040", "cross2040_matched", "cov2040", "above30", "above30x", "above15", "grids", "steps", "comparisons", "combined_growth",
          "gentie_growth", "gentie_growth_mw", "combined_growth_mw"):
    print(k, results[k])
for m in members:
    print(m["state"], {k: (None if m[k] is None else round(m[k], 2)) for k in ("cov_m", "cov_m20", "cov_nolc", "cov20", "ratio", "ratio20", "ratio_re", "ratio_re_up", "ratio_re_x", "ratio20_re", "ratio_vre", "ratio_ember", "ratio_ace", "ratio_re_ace", "tested_mw", "renewables", "total", "max_twh", "net_imports")})
