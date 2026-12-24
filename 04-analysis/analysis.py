"""Reproduce every table, figure and headline number of the paper.

Run from anywhere:  python analysis.py
Inputs:  ../03-data/raw/*.csv   Outputs: output/, ../figures/
"""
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
geo = {(r["member_state"], r["year"]): float(r["geothermal_mw"]) for r in read("irena_geothermal.csv")}
peaks = {r["member_state"]: float(r["peak_gw"]) * 1000 for r in read("aims3_peaks.csv")}
ember, ember20, netimp = {}, {}, {}
for r in read("ember_2020_2024.csv"):
    m, y = r["member_state"], r["year"]
    v = {k: float(r[k + "_gw"]) * 1000 for k in ("total", "renewables", "solar_wind", "other_renewables", "hydro")}
    if (m, y) in geo:  # Ember omits most geothermal capacity: replace its "other renewables" with IRENA
        add = geo[m, y] - v["other_renewables"]
        v["total"] += add
        v["renewables"] += add
    if y == "2024":
        ember[m], netimp[m] = v, float(r["net_imports_twh"])
    else:
        ember20[m] = v
arrangement = read("link_arrangements.csv")
grids = read("malaysia_grids_2024.csv")
req25 = read("aims3_2025_re_target.csv")
aims2040 = {r["no"]: float(r["aims3_re_target_2040_mw"]) for r in read("aims3_2040_re_target.csv")}

STATE = {"Peninsular Malaysia": "Malaysia", "Sarawak": "Malaysia", "Sabah": "Malaysia",
         "West Kalimantan": "Indonesia", "North Kalimantan": "Indonesia", "Sumatera": "Indonesia",
         "Kalimantan": "Indonesia", "Java": "Indonesia", "Singapore": "Singapore",
         "Thailand": "Thailand", "Lao PDR": "Lao PDR", "Vietnam": "Vietnam", "Cambodia": "Cambodia",
         "Myanmar": "Myanmar", "Brunei": "Brunei", "Philippines": "Philippines"}
SG, TH, TL, LV = ("Peninsular Malaysia - Singapore", "Thailand - Peninsular Malaysia",
                  "Thailand - Lao PDR", "Lao PDR - Vietnam")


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
progress = [
    ("Grid-to-grid; the two Lao PDR borders left out", T24 - L24, required - lao_borders, "Matched"),
    ("Same, Singapore link at 1,000 MW", sum(sg1000.values()) - L24, required - lao_borders, "Matched"),
    ("Grid-to-grid; Lao borders held at present grid-to-grid", T24, restated, "Matched (assumed)"),
    ("Combined, 2020 status table", T20, required, "Matched (inferred)"),
    ("Grid-to-grid over the scenario as printed", T24, required, "Mismatched"),
    ("APAEC 2025 total over the scenario as printed", totals["apaec"], required, "Not verifiable"),
]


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
members = []
for s in states:
    a, u, c, x = s24.get(s, 0.0), sup.get(s, 0.0), s20.get(s, 0.0), sx.get(s, 0.0)
    e, p = ember[s], peaks.get(s)
    am, um, rm = base_matched.get(s, 0.0), sg_matched.get(s, 0.0), req_matched.get(s, 0.0)
    members.append(dict(
        state=s, mw24=a, mwsg=u, mw20=c, mwx=x, required=req_state.get(s, 0.0),
        matched=am, required_matched=rm, cov_m=100 * am / rm, cov_m_up=100 * um / rm,
        e24=100 * a / T24, h24=50 * a / T24, ex=100 * x / sum(exchange.values()), e20=100 * c / T20,
        total=e["total"] / 1000, renewables=e["renewables"] / 1000, solar_wind=e["solar_wind"] / 1000,
        peak=p / 1000 if p else None,
        ratio=100 * a / e["total"], ratio_up=100 * u / e["total"],
        ratio_re=100 * a / e["renewables"], ratio_re_up=100 * u / e["renewables"],
        ratio20_re=100 * c / ember20[s]["renewables"] if ember20[s]["renewables"] else None,
        ratio_vre=100 * a / e["solar_wind"], ratio_vre_up=100 * u / e["solar_wind"],
        ratio_peak=100 * a / p if p else None, ratio_peak_up=100 * u / p if p else None,
        ratio20_peak=100 * c / p if p else None,
        cov=100 * a / req_state[s], cov_up=100 * u / req_state[s], cov20=100 * c / req_state[s],
        net_imports=netimp[s], max_twh=a * 8760 / 1e6, max_twh20=c * 8760 / 1e6,
        max_twh_up=u * 8760 / 1e6))
THRESHOLD = 30  # EC Expert Group (2017): nominal capacity / installed renewable capacity, and / peak load
above24 = [m["state"] for m in members if m["ratio_re"] >= THRESHOLD]
above20 = [m["state"] for m in members if m["ratio20_re"] and m["ratio20_re"] >= THRESHOLD]
both24 = [m["state"] for m in members if m["peak"] and min(m["ratio_re"], m["ratio_peak"]) >= THRESHOLD]
both20 = [m["state"] for m in members if m["peak"] and m["ratio20_re"] and min(m["ratio20_re"], m["ratio20_peak"]) >= THRESHOLD]

# ------------------------------------------------ 3. Malaysia's three unconnected grids
GRID_LINKS = {"Peninsular Malaysia": (SG, TH), "Sarawak": ("Sarawak - West Kalimantan",), "Sabah": ()}
grid_rows = []
for g in grids:
    name, inst = g["grid"], mw(g, "installed_mw")
    c, c1 = sum(base[x] for x in GRID_LINKS[name]), sum(sg1000[x] for x in GRID_LINKS[name])
    grid_rows.append(dict(grid=name, mw=c, mw_up=c1, installed=inst,
                          r_inst=100 * c / inst, r_inst_up=100 * c1 / inst,
                          r_peak=100 * c / mw(g, "aims3_peak_mw")))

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
    ("2024 table, ongoing 525 MW added", "Grid-to-grid", m_up, sum(upgraded.values()), "Matched, one entry added"),
    ("2024 table, Energy Exchange links only", "Grid-to-grid", malaysia(exchange), sum(exchange.values()), "Matched"),
    ("2020 status table", "Combined", m_2020, T20, "Matched"),
    ("2024 map note", "Combined", m_base, totals["profiles_map"], "Mismatched"),
    ("APAEC 2026-2030", "Combined", m_base, totals["apaec"], "Mismatched"),
]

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
    above24=above24, above20=above20, both24=both24, both20=both20, grids=grid_rows, members=members,
    steps=[(n, v, v - B, k) for n, v, k in steps],
    comparisons=[(a, b, n, d, 100 * n / d, c) for a, b, n, d, c in comparisons],
    reconcile=reconcile, diff2040=diff2040, numerator_effect=num, denominator_effect=den,
    total_gap=T20 - T24, tl_lv_gap=(status2020[TL] - base[TL]) + status2020[LV],
    combined_growth_mw=totals["apaec"] - T20, combined_growth=100 * (totals["apaec"] / T20 - 1),
    gentie_growth_mw=totals["updates_gentie"] - 5914, gentie_growth=100 * (totals["updates_gentie"] / 5914 - 1),
    union_projects=len(set(base) | set(status2020)))
(OUT / "results.json").write_text(json.dumps(results, indent=1))


# ------------------------------------------------ LaTeX tables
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
for name, note in [
        (SG, "Exchange. Second 525 also ongoing in 2020; EMA and Updates 2025: about 1,000"),
        (TH, "Exchange. 300 HVDC (2002; converters expected to expire 2027) and 80 HVAC (1980)"),
        ("Sarawak - West Kalimantan", "Labelled exchange; export of up to 230 (2015)")]:
    link_rows.append([name, f"{status2020[name]:,.0f}", f"{base[name]:,.0f}",
                      f"{mw(p[name], 'ongoing_to_2024_mw_low'):,.0f}" if p[name]["ongoing_to_2024_mw_low"] else "-",
                      note])
link_rows.append(["Total", f"{m_2020:,.0f}", f"{m_base:,.0f}", f"{m_up - m_base:,.0f}", "-"])
table("table_links.tex", "p{3.8cm}rrrp{6.0cm}",
      ["Link", "2020 (AIMS III)", "2024 (ACE)", "Ongoing (ACE)", "Arrangement and status"],
      link_rows)

table("table_reconcile.tex", "p{2.6cm}rrp{1.9cm}",
      ["Column", "Printed", "Sum of cells", "Difference"], reconcile)

table("table_progress.tex", "p{6.6cm}rrrp{2.6cm}",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Progress (%)", "Comparison"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}", c] for n, v, d, c in progress])

table("table_coverage.tex", "p{2.1cm}p{2.9cm}p{1.5cm}p{1.8cm}p{2.3cm}p{1.8cm}p{1.8cm}",
      ["Member state", "Matched: existing / scenario MW", "Matched (%)", "Matched, SG 1,000 (%)",
       "Grid over printed scenario (%)", "Combined 2020 MW", "Combined 2020 (%)"],
      [[m["state"], f"{m['matched']:,.0f} / {m['required_matched']:,.0f}", f"{m['cov_m']:.1f}", f"{m['cov_m_up']:.1f}",
        f"{m['cov']:.1f}", f"{m['mw20']:,.0f}", f"{m['cov20']:.1f}"] for m in members])

trade_states = ["Thailand", "Lao PDR", "Vietnam", "Cambodia", "Malaysia", "Myanmar", "Singapore"]
M = {m["state"]: m for m in members}
table("table_trade.tex", "p{2.1cm}p{2.1cm}p{2.6cm}p{2.1cm}p{2.6cm}p{3.0cm}",
      ["Member state", "Grid-to-grid MW", "Most it could carry (TWh a year)", "Net imports 2024 (TWh)",
       "Net trade / grid-to-grid maximum", "Maximum with combined 2020 capacity (TWh)"],
      [[s, f"{M[s]['mw24']:,.0f}", f"{M[s]['max_twh']:.2f}", f"{M[s]['net_imports']:.2f}",
        f"{abs(M[s]['net_imports']) / M[s]['max_twh']:.2f}", f"{M[s]['max_twh20']:.1f}"] for s in trade_states])


def opt(v, fmt="{:.1f}"):
    return "-" if v is None else fmt.format(v)


table("table_national.tex", "p{2.0cm}p{1.2cm}p{1.5cm}p{1.0cm}p{1.5cm}p{1.9cm}p{1.3cm}p{2.2cm}p{1.6cm}",
      ["Member state", "Renew. GW", "Solar+wind GW", "Peak GW", "Links / renew. (%)", "Links / solar+wind (%)",
       "Links / peak (%)", "Combined 2020 / renew. 2020 (%)", "Combined 2020 / peak (%)"],
      [[m["state"], f"{m['renewables']:.2f}", f"{m['solar_wind']:.2f}", opt(m["peak"]), f"{m['ratio_re']:.1f}",
        f"{m['ratio_vre']:,.1f}", opt(m["ratio_peak"]), opt(m["ratio20_re"]), opt(m["ratio20_peak"])]
       for m in members])

table("table_grids.tex", "p{3.2cm}rrrrr",
      ["Malaysian grid", "Links MW", "Installed MW", "Of installed (%)", "Links with SG 1,000 MW", "Of installed (%)"],
      [[g["grid"], f"{g['mw']:,.0f}", f"{g['installed']:,.0f}", f"{g['r_inst']:.1f}",
        f"{g['mw_up']:,.0f}", f"{g['r_inst_up']:.1f}"] for g in grid_rows])

table("table_matrix.tex", "p{5.6cm}p{2.2cm}rrrp{3.8cm}",
      ["Basis", "Category", "Malaysia MW", "Total MW", "Share (%)", "Comparison"],
      [[a, b, f"{n:,.0f}", f"{d:,.0f}", f"{100 * n / d:.1f}", c] for a, b, n, d, c in comparisons])

table("table_states.tex", "lrrrrr",
      ["Member state", "Grid MW", "Endpoint share (%)", "Half share (%)", "Exchange share (%)", "2020 share (%)"],
      [[m["state"], f"{m['mw24']:,.0f}", f"{m['e24']:.1f}", f"{m['h24']:.1f}", f"{m['ex']:.1f}", f"{m['e20']:.1f}"]
       for m in members if m["mw24"] or m["mw20"]])

table("table_template.tex", "p{2.7cm}p{2.2cm}p{1.7cm}p{1.4cm}p{1.8cm}p{1.0cm}p{2.0cm}p{1.2cm}",
      ["Link and grid", "Category and arrangement", "Direction", "Rating basis", "Status", "MW", "As of and source", "Counted for"],
      [["Peninsular - Singapore", "Grid-to-grid, exchange", "Both ways", "Not stated", "Upgraded Aug 2022", "about 1,000", "Oct 2022, EMA; category ACE", "Both ends"],
       ["Thailand - Peninsular, HVAC", "Grid-to-grid, exchange", "Not stated", "Line capacity", "Existing (1980)", "80", "Sep 2024, ACE", "Both ends"],
       ["Thailand - Peninsular, HVDC", "Grid-to-grid, exchange", "Not stated", "Line capacity", "Existing; expiry 2027", "300", "Sep 2024, ACE", "Both ends"],
       ["Sarawak - West Kalimantan", "Grid-to-grid, exchange", "Export from Sarawak", "Export ceiling", "Existing", "230", "Sep 2024, ACE", "Both ends"],
       ["Sabah (no link)", "-", "-", "-", "None existing", "0", "Sep 2024, ACE", "-"]])

# ------------------------------------------------ Figure 1
import numpy as np
show = [m for m in members if m["required"] and (m["mw24"] or m["mw20"])]
show.sort(key=lambda m: m["cov20"])
y = np.arange(len(show))
fig, ax = plt.subplots(figsize=(7.4, 3.8))
for off, key, colour, hatch, label in (
        (0.27, "cov", "white", "////", "Grid-to-grid over printed scenario (mismatched for Thailand, Lao PDR, Vietnam)"),
        (0.0, "cov_m", "#2166ac", "", "Grid-to-grid, matched (Lao PDR borders with Thailand and Vietnam left out)"),
        (-0.27, "cov20", "#bdbdbd", "", "Combined 2020 status table")):
    vals = [m[key] for m in show]
    ax.barh(y + off, vals, height=0.26, color=colour, hatch=hatch, edgecolor="#333333", linewidth=0.6, label=label)
    for yy, v in zip(y + off, vals):
        ax.text(v + 1, yy, f"{v:.0f}", va="center", fontsize=6.5)
ax.set_yticks(y)
ax.set_yticklabels([m["state"] for m in show], fontsize=8)
ax.set_xlabel("Existing capacity as percent of the 2025 scenario's cross-border capacity", fontsize=8.5)
ax.set_xlim(0, 105)
ax.tick_params(axis="x", labelsize=8)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=7, frameon=False, loc="upper center", bbox_to_anchor=(0.42, -0.15), ncol=1)
fig.tight_layout()
fig.savefig(FIG / "fig_progress_by_state.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_progress_by_state.png", dpi=400, bbox_inches="tight")

for k in ("required", "progress", "cross2040", "cross2040_matched", "cov2040", "both24", "both20", "above24", "above20", "grids", "steps", "comparisons", "combined_growth",
          "gentie_growth", "gentie_growth_mw", "combined_growth_mw"):
    print(k, results[k])
for m in members:
    print(m["state"], {k: (None if m[k] is None else round(m[k], 2)) for k in ("cov_m", "cov_m_up", "cov", "cov20", "ratio_re", "ratio_re_up", "ratio20_re", "ratio_peak", "ratio20_peak", "ratio_vre", "renewables", "max_twh", "net_imports")})
