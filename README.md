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
| `link_dates_2024.csv` | Commercial operation years of the lines that differ between the 2020 and 2024 tables | Same, project profile pages |
| `transitionzero_2024_existing.csv` | Existing capacity by interconnector | [TransitionZero, From Vision to Voltage (2024)](https://blog.transitionzero.org/hubfs/Analysis/TZ-APG%20-%20From%20Vision%20to%20Voltage%20-%20Report.pdf), p. 12 |
| `irena_offgrid_2020_2024.csv` | Off-grid renewable and solar capacity, subtracted from the totals | IRENA, Renewable Capacity Statistics 2025, off-grid tables |
| `national_imports_2024.csv` | Imports and import capacity from national sources | [Thailand EPPO electricity statistics](https://www.eppo.go.th/energy-statistics/electricity-statistic/); Electricity Authority of Cambodia, Salient Features until December 2024 |
| `aims3_2020_existing.csv` | Official status, September 2020 | [ACE, AIMS III Phase 1 and 2 Summary Report](https://aseanenergy.org/publications/asean-interconnection-masterplan-study-aims-iii-report), Table 3-16, p. 73 |
| `aims3_2040_re_target.csv` | ASEAN RE target scenario, 2040 | Same table |
| `aims3_2025_re_target.csv` | ASEAN RE target scenario, 2025, by link | Same table |
| `aims3_peak_load.csv` | Rounded peak load of six member states | AIMS III Phase 1 and 2 Summary Report, pp. 58-61 |
| `malaysia_grids_official.csv` | Malaysia's three grids: capacity (31 Dec 2021), self-generation capacity and maximum demand (2022) | Source: Energy Commission, [Malaysia Energy Statistics Handbook 2023](https://www.st.gov.my/sites/default/files/2026-02/Malaysia_Energy_Statistics_Handbook_2023.pdf) |
| `aesy2026_capacity_2024.csv` | Total and renewable capacity of ten states, 2024 | ACE, ASEAN Energy Statistical Yearbook 2026, Tables 5.4 and 6.10 |
| `cambodia_accounts.csv` | Cambodia's hydropower, imports and generation, 2023-2024 | Electricity Authority of Cambodia, Salient Features until December 2024; Ember; ACE yearbook Table 5.7 |
| `published_totals.csv` | Regional totals | The two documents above, [ASEAN Power Grid Updates 2025](https://aseanenergy.org/publications/asean-power-grid-updates-2025) and [APAEC 2026-2030](https://aseanenergy.org/publications/asean-plan-of-action-for-energy-cooperation-apaec-2026-2030) |
| `ember_2020_2024.csv` | Fossil and nuclear capacity (total less renewables) and net imports | [Ember, Yearly electricity data](https://ember-energy.org/data/yearly-electricity-data/), CC BY 4.0, retrieved 2026-12-24 |
| `irena_2020_2024.csv` | Renewable, solar and wind capacity, 2020 and 2024 | [IRENA, Renewable Capacity Statistics 2025](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2025/Mar/IRENA_DAT_RE_Capacity_Statistics_2025.pdf) |

## Licence

Code: MIT (`LICENSE`). Compiled tables: CC BY 4.0. Underlying figures remain those of their publishers;
Ember data are used under CC BY 4.0.
