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
ember = {r["member_state"]: {k: float(r[k + "_gw"]) * 1000 for k in ("total", "renewables", "solar_wind")}
         for r in read("ember_capacity_by_source_2024.csv")}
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
combined_updates = totals["updates_g2g"] + totals["updates_gentie"]
lao_borders = sum(mw(r, "mw") for r in cross if r["no"] in ("9", "10"))
progress = [
    ("Grid-to-grid, 2024 table", T24, required),
    ("Grid-to-grid, Singapore link at 1,000 MW", sum(sg1000.values()), required),
    ("Combined, 2020 status table", T20, required),
    ("Combined, APAEC 2025 total", totals["apaec"], required),
    ("Grid-to-grid, without the two Lao PDR borders", T24 - base[TL] - base.get(LV, 0), required - lao_borders),
]
req_state = {}
for r in cross:
    for end in (r["end_a"], r["end_b"]):
        req_state[STATE[end]] = req_state.get(STATE[end], 0.0) + mw(r, "mw")

# ------------------------------------------------ 2. national adequacy, all ten member states
s24, s20, sup, sx = by_state(base), by_state(status2020), by_state(sg1000), by_state(exchange)
states = sorted(ember, key=lambda s: (-s24.get(s, 0), s))
members = []
for s in states:
    a, u, c, x = s24.get(s, 0.0), sup.get(s, 0.0), s20.get(s, 0.0), sx.get(s, 0.0)
    e = ember[s]
    members.append(dict(
        state=s, mw24=a, mwsg=u, mw20=c, mwx=x, required=req_state.get(s, 0.0),
        e24=100 * a / T24, h24=50 * a / T24, ex=100 * x / sum(exchange.values()), e20=100 * c / T20,
        **{k: v / 1000 for k, v in e.items()},
        ratio=100 * a / e["total"], ratio_up=100 * u / e["total"],
        ratio_re=100 * a / e["renewables"], ratio_re_up=100 * u / e["renewables"], ratio20_re=100 * c / e["renewables"],
        ratio_vre=100 * a / e["solar_wind"], ratio_vre_up=100 * u / e["solar_wind"],
        cov=100 * a / req_state[s], cov_up=100 * u / req_state[s], cov20=100 * c / req_state[s]))
THRESHOLD = 30  # EC Expert Group (2017): nominal capacity / installed renewable capacity
above24 = [m["state"] for m in members if m["ratio_re"] >= THRESHOLD]
above20 = [m["state"] for m in members if m["ratio20_re"] >= THRESHOLD]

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
    required=required, lao_borders=lao_borders,
    progress=[(n, v, d, 100 * v / d) for n, v, d in progress],
    above24=above24, above20=above20, grids=grid_rows, members=members,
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
        r["operational_projects"] or "-"] for r in read("published_totals.csv")])

p = {r["connection"]: r for r in projects}
link_rows = []
for name, note in [
        (SG, "Exchange. Second 525 also ongoing in 2020; EMA and Updates 2025: about 1,000"),
        (TH, "Exchange. 300 HVDC (2002) and 80 HVAC (1980)"),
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

table("table_progress.tex", "p{7.0cm}rrr",
      ["Existing capacity counted", "Existing MW", "Scenario MW, 2025", "Existing as % of scenario"],
      [[n, f"{v:,.0f}", f"{d:,.0f}", f"{100 * v / d:.1f}"] for n, v, d in progress])

table("table_coverage.tex", "lrrrrrr",
      ["Member state", "Scenario MW", "Grid MW", "Grid (%)", "With SG 1,000 (%)", "Combined 2020 MW", "Combined 2020 (%)"],
      [[m["state"], f"{m['required']:,.0f}", f"{m['mw24']:,.0f}", f"{m['cov']:.1f}", f"{m['cov_up']:.1f}",
        f"{m['mw20']:,.0f}", f"{m['cov20']:.1f}"] for m in members])

table("table_national.tex", "lrrrrrrr",
      ["Member state", "Total GW", "Renew. GW", "Solar+wind GW", "Of total (%)", "Of renew. (%)",
       "Of solar+wind (%)", "Of renew., combined 2020 (%)"],
      [[m["state"], f"{m['total']:.2f}", f"{m['renewables']:.2f}", f"{m['solar_wind']:.2f}",
        f"{m['ratio']:.1f}", f"{m['ratio_re']:.1f}", f"{m['ratio_vre']:,.1f}", f"{m['ratio20_re']:.1f}"]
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

table("table_template.tex", "p{2.8cm}p{2.2cm}p{1.8cm}p{1.5cm}p{1.9cm}rp{1.7cm}",
      ["Link and grid", "Category and arrangement", "Direction", "Rating basis", "Status", "MW", "As of and source"],
      [["Peninsular - Singapore", "Grid-to-grid, exchange", "Both ways", "Not stated", "Upgraded Aug 2022", "about 1,000", "Oct 2022, EMA"],
       ["Thailand - Peninsular", "Grid-to-grid, exchange", "Not stated", "Line capacity", "Existing", f"{base[TH]:,.0f}", "Sep 2024, ACE"],
       ["Sarawak - West Kalimantan", "Grid-to-grid, exchange", "Export from Sarawak", "Export ceiling", "Existing", "230", "Sep 2024, ACE"],
       ["Sabah (no link)", "-", "-", "-", "None existing", "0", "Sep 2024, ACE"]])

# ------------------------------------------------ Figure 1
labels = [s[0] for s in steps][::-1]
deltas = [s[1] - B for s in steps][::-1]
values = [s[1] for s in steps][::-1]
fig, ax = plt.subplots(figsize=(7.4, 3.0))
ax.barh(range(len(steps)), deltas, color=["#b2182b" if d < 0 else "#2166ac" for d in deltas], height=0.62)
for i, (d, v) in enumerate(zip(deltas, values)):
    ax.text(d + (0.5 if d > 0 else -0.5), i, f"{d:+.1f} pts (share {v:.1f}%)",
            va="center", ha="left" if d > 0 else "right", fontsize=8)
ax.axvline(0, color="black", linewidth=0.9)
ax.set_yticks(range(len(steps)))
ax.set_yticklabels(labels, fontsize=8)
ax.set_xlim(-54, 32)
ax.set_xlabel(f"Change in Malaysia's share from the {B:.1f}% baseline (percentage points)", fontsize=8.5)
ax.tick_params(axis="x", labelsize=8)
ax.spines[["top", "right", "left"]].set_visible(False)
ax.tick_params(axis="y", length=0)
fig.tight_layout()
fig.savefig(FIG / "fig_one_at_a_time.pdf", bbox_inches="tight")
fig.savefig(FIG / "fig_one_at_a_time.png", dpi=400, bbox_inches="tight")

for k in ("required", "progress", "above24", "above20", "grids", "steps", "comparisons", "combined_growth",
          "gentie_growth", "gentie_growth_mw", "combined_growth_mw"):
    print(k, results[k])
for m in members:
    print(m["state"], {k: round(m[k], 1) for k in ("mw24", "required", "cov", "cov_up", "cov20", "ratio", "ratio_re", "ratio_re_up", "ratio20_re")})
