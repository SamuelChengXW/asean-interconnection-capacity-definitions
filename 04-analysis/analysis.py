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
grids = read("aims3_grids.csv")
aims2040 = {r["no"]: float(r["aims3_re_target_2040_mw"]) for r in read("aims3_2040_re_target.csv")}

STATE = {"Peninsular Malaysia": "Malaysia", "Sarawak": "Malaysia", "West Kalimantan": "Indonesia",
         "Singapore": "Singapore", "Thailand": "Thailand", "Lao PDR": "Lao PDR",
         "Vietnam": "Vietnam", "Cambodia": "Cambodia", "Myanmar": "Myanmar"}
SG, TH, TL = ("Peninsular Malaysia - Singapore", "Thailand - Peninsular Malaysia",
              "Thailand - Lao PDR")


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
status2020 = links(aims, "existing_2020_mw")              # AIMS III Table 3-16
assert sum(base.values()) == totals["profiles_table"] == 2870
assert sum(status2020.values()) == totals["aims3_status"] == 7650


def share(lk):
    return 100 * malaysia(lk) / sum(lk.values())


B = share(base)
tl_n1 = {**base, TL: 700.0}                               # profile text, N-1
th_hvdc = {**base, TH: 300.0}                             # drop the 80 MW HVAC line
sg1000 = {**base, SG: 1000.0}                             # EMA / ACE Updates 2025 figure
exchange = {r["connection"]: mw(r, "energy_exchange_mw") for r in arrangement if mw(r, "energy_exchange_mw")}
for r in arrangement:
    assert mw(r, "energy_exchange_mw") + mw(r, "power_purchase_mw") == base[r["connection"]]
assert set(base) == {r["connection"] for r in arrangement}

# ------------------------------------------------ one change at a time
steps = [
    ("Singapore link at 1,000 MW", share(sg1000), "Status or rating"),
    ("Keep only Energy Exchange links", share(exchange), "Arrangement"),
    ("Thailand-Lao PDR at N-1 (700 MW)", share(tl_n1), "Rating"),
    ("Use 2.8 GW summary total", 100 * malaysia(base) / totals["updates_g2g"], "Rounding"),
    ("Omit 80 MW Thailand-Malaysia HVAC line", share(th_hvdc), "Coverage"),
    ("Split each line between its two ends", B / 2, "Attribution"),
    ("Use 2020 table (incl. generation lines)", share(status2020), "Scope and date"),
]

# ------------------------------------------------ Malaysia against each total
m_base, m_up, m_2020 = malaysia(base), malaysia(upgraded), malaysia(status2020)
comparisons = [
    ("2024 table", "Grid-to-grid", m_base, sum(base.values()), "Matched"),
    ("2024 table, Singapore link 1,000 MW", "Grid-to-grid", malaysia(sg1000), sum(sg1000.values()), "Matched, one entry revised"),
    ("2024 table, ongoing 525 MW added", "Grid-to-grid", m_up, sum(upgraded.values()), "Matched, one entry added"),
    ("2024 table, Energy Exchange links only", "Grid-to-grid", malaysia(exchange), sum(exchange.values()), "Matched"),
    ("2020 status table", "Combined", m_2020, sum(status2020.values()), "Matched"),
    ("Updates 2025 summary figure", "Grid-to-grid", m_base, totals["updates_g2g"], "Near match"),
    ("2024 map note", "Combined", m_base, totals["profiles_map"], "Mismatched"),
    ("APAEC 2026-2030", "Combined", m_base, totals["apaec"], "Mismatched"),
]

# ------------------------------------------------ all member states
s24, s20, sup, sx = by_state(base), by_state(status2020), by_state(sg1000), by_state(exchange)
states = sorted(s24, key=lambda s: -s24[s])
members = [dict(state=s, mw24=s24[s], e24=100 * s24[s] / 2870, h24=50 * s24[s] / 2870,
                mwx=sx.get(s, 0.0), ex=100 * sx.get(s, 0.0) / sum(exchange.values()),
                mw20=s20.get(s, 0.0), e20=100 * s20.get(s, 0.0) / 7650,
                **{k: v / 1000 for k, v in ember[s].items()},
                ratio=100 * s24[s] / ember[s]["total"], ratio_up=100 * sup[s] / ember[s]["total"],
                ratio_re=100 * s24[s] / ember[s]["renewables"], ratio_re_up=100 * sup[s] / ember[s]["renewables"],
                ratio_vre=100 * s24[s] / ember[s]["solar_wind"], ratio_vre_up=100 * sup[s] / ember[s]["solar_wind"],
                xratio_vre=100 * sx.get(s, 0.0) / ember[s]["solar_wind"],
                ratio20_re=100 * s20.get(s, 0.0) / ember[s]["renewables"])
           for s in states]

# ------------------------------------------------ source-table reconciliation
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

# ------------------------------------------------ Malaysia's three unconnected grids
GRID_LINKS = {"Peninsular Malaysia": (SG, TH), "Sarawak": ("Sarawak - West Kalimantan",), "Sabah": ()}
grid_rows = []
for g in grids:
    name, inst, peak = g["grid"], float(g["installed_gw"]) * 1000, float(g["peak_gw"]) * 1000
    c = sum(base[x] for x in GRID_LINKS[name])
    c1 = sum(sg1000[x] for x in GRID_LINKS[name])
    grid_rows.append(dict(grid=name, mw=c, mw_up=c1, installed=inst, peak=peak,
                          r_inst=100 * c / inst, r_inst_up=100 * c1 / inst,
                          r_peak=100 * c / peak, r_peak_up=100 * c1 / peak))

# ------------------------------------------------ AIMS III 2040 column against the ACE 2024 table
assert sum(aims2040.values()) == 33487
diff2040 = {r["no"]: aims2040.get(r["no"], 0) - mw(r, "aims3_2040_mw") for r in projects}
diff2040 = {k: v for k, v in diff2040.items() if v}
assert diff2040 == {"8a": 71, "9": 4727, "10": 4375}

# ------------------------------------------------ numerator / denominator split (order averaged)
T24, T20 = sum(base.values()), sum(status2020.values())
num = ((100 * m_2020 / T24 - B) + (share(status2020) - 100 * m_base / T20)) / 2
den = (share(status2020) - B) - num

results = dict(
    base=B, half=B / 2, upgraded=share(upgraded), upgraded_half=share(upgraded) / 2,
    status2020=share(status2020), status2020_half=share(status2020) / 2,
    malaysia_mw=[m_base, m_up, m_2020],
    totals=[sum(base.values()), sum(upgraded.values()), sum(status2020.values())],
    steps=[(n, v, v - B, k) for n, v, k in steps],
    comparisons=[(a, b, n, d, 100 * n / d, c) for a, b, n, d, c in comparisons],
    members=members, reconcile=reconcile,
    numerator_effect=num, denominator_effect=den,
    exchange_mw=sum(exchange.values()), purchase_mw=T24 - sum(exchange.values()),
    malaysia_exchange=share(exchange), sg1000=share(sg1000), grids=grid_rows, diff2040=diff2040,
    combined_growth=100 * (totals["apaec"] / T20 - 1),
    gentie_growth=100 * (totals["updates_gentie"] / 5914 - 1),
    union_projects=len(set(base) | set(status2020)),
    tl_lv_gap=(status2020[TL] - base[TL]) + status2020["Lao PDR - Vietnam"],
    total_gap=sum(status2020.values()) - sum(base.values()),
)
(OUT / "results.json").write_text(json.dumps(results, indent=1))

# ------------------------------------------------ LaTeX tables
def table(name, spec, header, rows):
    esc = lambda c: str(c).replace("&", r"\&").replace("%", r"\%")
    body = [" & ".join(map(esc, r)) + r" \\" for r in rows]
    (OUT / name).write_text("\n".join([r"\begin{tabular}{@{}" + spec + "@{}}", r"\toprule",
                                        " & ".join(map(esc, header)) + r" \\", r"\midrule",
                                        *body, r"\bottomrule", r"\end{tabular}"]) + "\n")


table("table_totals.tex", "p{5.6cm}rp{3.2cm}p{3.3cm}r",
      ["Source", "MW", "Data as of", "Category", "Projects"],
      [[r["source"], f"{float(r['total_mw']):,.0f}", r["as_of"], r["category"],
        r["operational_projects"] or "-"] for r in read("published_totals.csv")])

p = {r["connection"]: r for r in projects}
link_rows = []
for name, short, note in [
        (SG, "Peninsular Malaysia - Singapore", "Energy Exchange. EMA and Updates 2025: about 1,000 after upgrade"),
        (TH, "Thailand - Peninsular Malaysia", "Energy Exchange. 300 HVDC (2002) and 80 HVAC (1980)"),
        ("Sarawak - West Kalimantan", "Sarawak - West Kalimantan", "Energy Exchange. Export ceiling of up to 230 (2015)")]:
    link_rows.append([short, f"{status2020[name]:,.0f}", f"{base[name]:,.0f}",
                      f"{mw(p[name], 'ongoing_to_2024_mw_low'):,.0f}" if p[name]["ongoing_to_2024_mw_low"] else "-",
                      note])
link_rows.append(["Total", f"{m_2020:,.0f}", f"{m_base:,.0f}",
                  f"{m_up - m_base:,.0f}", "-"])
table("table_links.tex", "p{4.0cm}rrrp{6.6cm}",
      ["Link", "2020 (AIMS III)", "2024 (ACE)", "Ongoing (ACE)", "Arrangement and rating detail"],
      link_rows)

table("table_reconcile.tex", "p{2.6cm}rrp{1.9cm}",
      ["Column", "Printed", "Sum of cells", "Difference"], reconcile)

table("table_matrix.tex", "p{5.6cm}p{2.2cm}rrrp{3.8cm}",
      ["Basis", "Category", "Malaysia MW", "Total MW", "Share (%)", "Comparison"],
      [[a, b, f"{n:,.0f}", f"{d:,.0f}", f"{100 * n / d:.1f}", c] for a, b, n, d, c in comparisons])

table("table_states.tex", "lrrrrrrr",
      ["Member state", "Grid MW", "Share (%)", "Half (%)", "Exch. MW", "Exch. share (%)",
       "2020 MW", "2020 share (%)"],
      [[m["state"], f"{m['mw24']:,.0f}", f"{m['e24']:.1f}", f"{m['h24']:.1f}", f"{m['mwx']:,.0f}",
        f"{m['ex']:.1f}", f"{m['mw20']:,.0f}", f"{m['e20']:.1f}"] for m in members])

table("table_national.tex", "lrrrrrrr",
      ["Member state", "Total GW", "Renew. GW", "Solar+wind GW", "Of total (%)", "Of renew. (%)",
       "Of solar+wind (%)", "Exch. of solar+wind (%)"],
      [[m["state"], f"{m['total']:.2f}", f"{m['renewables']:.2f}", f"{m['solar_wind']:.2f}",
        f"{m['ratio']:.1f}", f"{m['ratio_re']:.1f}", f"{m['ratio_vre']:,.1f}", f"{m['xratio_vre']:,.1f}"]
       for m in members])

table("table_grids.tex", "p{3.2cm}rrrrr",
      ["Malaysian grid", "Links MW", "Installed GW", "Peak GW", "Of installed (%)", "Of peak (%)"],
      [[g["grid"], f"{g['mw']:,.0f}", f"{g['installed'] / 1000:.1f}", f"{g['peak'] / 1000:.1f}",
        f"{g['r_inst']:.1f}", f"{g['r_peak']:.1f}"] for g in grid_rows])

table("table_template.tex", "p{3.6cm}p{2.0cm}p{2.3cm}p{2.6cm}rp{1.4cm}p{1.8cm}",
      ["Link", "Category and arrangement", "Rating basis", "Status", "MW", "As of", "Source"],
      [["Peninsular Malaysia - Singapore", "Grid-to-grid, exchange", "Not stated", "Upgraded Aug 2022", "about 1,000", "Oct 2022", "EMA"],
       ["Thailand - Peninsular Malaysia", "Grid-to-grid, exchange", "Line capacity", "Existing", f"{base[TH]:,.0f}", "Sep 2024", "ACE"],
       ["Sarawak - West Kalimantan", "Grid-to-grid, exchange", "Export ceiling", "Existing", "230", "Sep 2024", "ACE"],
       ["Malaysia, sum (endpoint credit)", "Grid-to-grid", "Mixed", "Existing", f"about {malaysia(sg1000):,.0f}", "Mixed", "ACE, EMA"]])

# ------------------------------------------------ Figure 1
labels = [s[0] for s in steps][::-1]
deltas = [s[1] - B for s in steps][::-1]
values = [s[1] for s in steps][::-1]
fig, ax = plt.subplots(figsize=(7.4, 3.6))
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

print(json.dumps({k: results[k] for k in ("base", "sg1000", "upgraded", "status2020", "malaysia_exchange", "exchange_mw", "purchase_mw", "combined_growth", "gentie_growth", "union_projects", "grids", "numerator_effect",
                                         "denominator_effect", "tl_lv_gap", "total_gap")}, indent=1))
for s in results["steps"]:
    print("step", s[0], round(s[1], 1), round(s[2], 1))
for c in results["comparisons"]:
    print("cmp", c[0], c[1], c[2], c[3], round(c[4], 1), c[5])
for m in members:
    print({k: (round(v, 1) if isinstance(v, float) else v) for k, v in m.items()})
print(reconcile)
