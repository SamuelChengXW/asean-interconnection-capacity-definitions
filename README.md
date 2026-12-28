# Capacity definitions in the ASEAN Power Grid: data and code

Source tables and the script that produces every table, figure and headline number of a study of the rise in
reported grid-to-grid capacity of the ASEAN Power Grid from 2,870 MW (2024 table) to 13,144 MW (2026 table): how
much of it already existed, what it does to Malaysia's share, and which line category describes recorded trade.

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
| `ace_updates_2026_existing.csv` | Existing grid-to-grid table published on 23 December 2026 | [ACE, APG Updates 2026](https://aseanenergy.org), PDF p. 22 |
| `ace_profiles_2026_lines.csv` | Existing cross-border lines: capacity, agreement, year | ACE, APG Interconnections Project Profiles Update 2026 (published 23 December 2026), printed pages |
| `vietnam_lines_plants.csv` | Export plants behind the nine Lao PDR-Vietnam lines | Power Engineering Consulting JSC 2 (as below) and JSC 4, VietNamNet and Windtech International, matched to ACE's line names |
| `vietnam_line_dates.csv` | Service dates of the nine lines and whether they follow the 2024 table | Vietnam Electricity notices and the other sources named in each row |
| `egat_lao_2021_2022.csv` | EGAT purchases from and sales to Lao PDR, contracted capacity, 2021 and 2022 | EGAT, Annual Report 2022, pp. 159-160 |
| `vietnam_substation_stations.csv` | Lao hydropower stations by the Vietnamese substation they are assigned to | Power Engineering Consulting JSC 2 (as below), Table 2 part I |
| `cambodia_import_capacity.csv` | Cambodia's import capacity and imports by country | Electricity Authority of Cambodia, Salient Features until December 2024, p. 1 |
| `ck_power_second_quarter.csv` | April-June output of two Lao stations and inflow to Nam Ngum 2, 2020-2025 | CK Power, Management Discussion and Analysis, second quarters of 2021, 2023, 2024 and 2025 |
| `link_arrangements.csv` | Energy exchange or power purchase, existing links | Same, project profile pages (PDF page numbers in file) |
| `link_dates_2024.csv` | Commercial operation years of the lines that differ between the 2020 and 2024 tables | Same, project profile pages |
| `transitionzero_2024_existing.csv` | Existing capacity by interconnector | [TransitionZero, From Vision to Voltage (2024)](https://blog.transitionzero.org/hubfs/Analysis/TZ-APG%20-%20From%20Vision%20to%20Voltage%20-%20Report.pdf), p. 12 |
| `irena_offgrid_2020_2024.csv` | Off-grid renewable and solar capacity, subtracted from the totals | IRENA, Renewable Capacity Statistics 2025, off-grid tables |
| `national_imports_2024.csv` | Imports and import capacity from national sources | [Thailand EPPO electricity statistics](https://www.eppo.go.th/energy-statistics/electricity-statistic/); Electricity Authority of Cambodia, Salient Features until December 2024 |
| `aims3_2020_existing.csv` | Official status, September 2020 | [ACE, AIMS III Phase 1 and 2 Summary Report](https://aseanenergy.org/publications/asean-interconnection-masterplan-study-aims-iii-report), Table 3-16, p. 73 |
| `aims3_2040_re_target.csv` | ASEAN RE target scenario, 2040 | Same table |
| `aims3_2025_re_target.csv` | ASEAN RE target scenario, 2025, by link | Same table |
| `malaysia_grids_official.csv` | Malaysia's three grids: capacity (31 Dec 2021), self-generation capacity and maximum demand (2022) | Source: Energy Commission, [Malaysia Energy Statistics Handbook 2023](https://www.st.gov.my/sites/default/files/2026-02/Malaysia_Energy_Statistics_Handbook_2023.pdf) |
| `aesy2026_capacity_2024.csv` | Total and renewable capacity of ten states, 2024 | ACE, ASEAN Energy Statistical Yearbook 2026, Tables 5.4 and 6.10 |
| `cambodia_accounts.csv` | Cambodia's hydropower, imports and generation, 2023-2024 | Electricity Authority of Cambodia, Salient Features until December 2024; Ember; ACE yearbook Table 5.7 |
| `published_totals.csv` | Regional totals | The two documents above, [ASEAN Power Grid Updates 2025](https://aseanenergy.org/publications/asean-power-grid-updates-2025) and [APAEC 2026-2030](https://aseanenergy.org/publications/asean-plan-of-action-for-energy-cooperation-apaec-2026-2030) |
| `ember_2020_2024.csv` | Fossil and nuclear capacity (total less renewables) and net imports | [Ember, Yearly electricity data](https://ember-energy.org/data/yearly-electricity-data/), CC BY 4.0, retrieved 2026-12-24 |
| `irena_2020_2024.csv` | Renewable, solar and wind capacity, 2020 and 2024 | [IRENA, Renewable Capacity Statistics 2025](https://www.irena.org/-/media/Files/IRENA/Agency/Publication/2025/Mar/IRENA_DAT_RE_Capacity_Statistics_2025.pdf) |
| `aims3_2025_optimum.csv`, `aims3_2025_base.csv`, `aims3_2040_base.csv` | Optimum Case and Base Case, 2025, and Base Case, 2040, by link | AIMS III Phase 1 and 2 Summary Report, Table 3-16 |
| `egat_neighbour_plants_2024.csv` | Lao plants contracted to Thailand, operating and future | Electricity Generating Authority of Thailand (EGAT), Annual Report 2024, p. 158 |
| `egat_trade_2024.csv`, `egat_trade_2023.csv`, `egat_trade_years.csv` | EGAT purchases and sales by country, 2019, 2020, 2023, 2024 | EGAT, Annual Reports 2020 and 2024 |
| `vietnam_lao_plants_2025.csv`, `vietnam_lao_plants_table2_only.csv` | Lao plants connected to Vietnam, and two marked as operating in only one part of the source | [Power Engineering Consulting JSC 2](https://pecc2.com/en/ky-1-giai-phap-nhap-khau-dien-bai-toan-dau-noi-va-giai-toa-cong-suat.html) (in Vietnamese) |
| `egat_trade_2025.csv` | EGAT purchases and sales by country, 2025 | EGAT, [Annual Report 2025](https://www.egat.co.th/home/en/wp-content/uploads/2026/06/EGAT_AR_EN_2025_260624.pdf), pp. 133-134 |
| `hongsa_generation.csv`, `hongsa_quarterly.csv` | Net generation of the Hongsa coal plant, by year 2018-2025 and by quarter from 2017 to 3Q 2026 | Banpu Power and Banpu factsheets; the issue used is named in each row ([factsheet page](https://www.banpupower.com/investor-relations/investor-starter-kit/factsheet/)) |
| `thailand_imports_2018_2025.csv`, `thailand_monthly_2017_2026.csv` | Thailand's import capacity and imports by year; imports and generation by month | EPPO electricity statistics, Tables 5.1-1Y, 5.2-1Y and 5.2-2 |
| `thailand_lao_lines.csv` | Seven grid-to-grid lines between Thailand and Lao PDR, capacity and start year | ACE/HAPUA project profiles 2024 |
| `link_use.csv` | Recorded trade on other grid-to-grid links | Energy Commission handbook, p. 81; Electricity Authority of Cambodia, Salient Features until December 2024 |

Tables that the paper mentions but does not print are in `04-analysis/output/`: `table_bridge.tex` (from the 2020
total to the 2025 total), `table_progress_full.tex` and `table_coverage.tex` (progress, all cases and by state),
`table_reconcile.tex` (column sums of the 2024 table), `table_sensitivity.tex` and `table_national_full.tex`
(national ratios), `table_trade.tex` and `table_use.tex` (trade by state and by link), `table_matrix.tex` and
`table_share_steps.tex` (Malaysia's regional share). `table_restated.tex`, `table_cases.tex` and `table_progress_2026.tex` are the restated editions, the result under other classifications and the comparison with the masterplan. `figures/fig_jump.pdf` and `fig_fuel.pdf` are Figures 1 and 2 of the paper.
`table_literature.tex` (what five other sources say about existing capacity) is transcribed by hand and is not produced
by the script. The remaining numbers are in `results.json`.

## Licence

Code: MIT (`LICENSE`). Compiled tables: CC BY 4.0. Underlying figures remain those of their publishers;
Ember data are used under CC BY 4.0.
