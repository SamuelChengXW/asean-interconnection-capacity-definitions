# Capacity definitions in the ASEAN Power Grid: data and code

Source tables and the script that produces every table, figure and headline number of a study of how
published ASEAN Power Grid interconnection capacity depends on definitions, what that implies for
renewable energy integration, and Malaysia's position.

## Run

```
pip install -r requirements.txt
python 04-analysis/analysis.py
```

Outputs go to `04-analysis/output/` (results and LaTeX tables) and `figures/`.

## Data (`03-data/raw/`)

All files are transcriptions of figures from public documents. The documents themselves are not
redistributed here.

| File | Content | Source |
|---|---|---|
| `apg_aims3_projects.csv` | Project table (MW) | [ACE/HAPUA, APG Interconnections Project Profiles, data as of 26 Sep 2024](https://aseanenergy.org/publications/asean-power-grid-interconnections-project-profiles), Table 1 |
| `link_arrangements.csv` | Energy exchange or power purchase, existing links | Same, project profile pages (PDF page numbers in file) |
| `aims3_2020_existing.csv` | Official status, September 2020 | [ACE, AIMS III Phase 1 and 2 Summary Report](https://aseanenergy.org/publications/asean-interconnection-masterplan-study-aims-iii-report), Table 3-16, p. 73 |
| `aims3_2040_re_target.csv` | ASEAN RE target scenario, 2040 | Same table |
| `aims3_2025_re_target.csv` | ASEAN RE target scenario, 2025, by link | Same table |
| `malaysia_grids_2024.csv` | Malaysia's three grids: installed capacity (Dec 2024), peak load | [Bernama, 12 Dec 2024](https://bernama.com/en/news.php?id=2373239); peaks from the AIMS III report, p. 60 |
| `published_totals.csv` | Regional totals | The two documents above, [ASEAN Power Grid Updates 2025](https://aseanenergy.org/publications/asean-power-grid-updates-2025) and [APAEC 2026-2030](https://aseanenergy.org/publications/asean-plan-of-action-for-energy-cooperation-apaec-2026-2030) |
| `ember_2020_2024.csv` | Installed, renewable, solar and wind capacity and net imports, 2020 and 2024 | [Ember, Yearly electricity data](https://ember-energy.org/data/yearly-electricity-data/), CC BY 4.0, retrieved 2026-12-24 |
| `irena_geothermal.csv` | Geothermal capacity, Indonesia and Philippines | [IRENA, Renewable Capacity Statistics 2025](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2025/Mar/IRENA_DAT_RE_Capacity_Statistics_2025.pdf), p. 45 |
| `aims3_peaks.csv` | Peak loads recorded in AIMS III | AIMS III summary report, pp. 58-61 |

## Licence

Code: MIT (`LICENSE`). Compiled tables: CC BY 4.0. Underlying figures remain those of their publishers;
Ember data are used under CC BY 4.0.
