# Hospital readmission risk analysis

**[Explore the report and ask the analyst](https://retail-customer-studio.vercel.app/hospital/)**

Try “What changes if we review 1+ instead of 3+ prior stays?” in **Ask analyst**. Expand the calculation for its scope and source rows, or save a report. The shared [FastAPI service](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/tree/main/portfolio) matches questions with MiniLM. This project supplies the [analysis functions](analyst/hospital_analysis.py) and aggregate evidence. Run `python -m unittest discover -s analyst/tests` to test the calculations.

**6,277 of 69,973 patients (8.97%)** had a recorded return in fewer than 30 days. Among patients with three or more inpatient visits in the previous year, the rate was **26.45%**. The much larger group with no prior visits accounted for **79.89% of all early returns**.

[One-page case study](report/Readmission-case-study.pdf) · [Interactive report](report/index.html) · [MySQL queries](sql/03_analysis.sql) · [Results](results/) · [Data guide](data/README.md)

Download the project and open `report/index.html` in a browser. It works offline. **Compare** puts return rates and case counts side by side. Select a row or use the arrow keys to see how many patients returned and what share of all early returns they accounted for. Choose **Rate** or **Returns** for a closer look at either measure. **Review coverage** compares four prior-stay thresholds. Both tables include the SQL behind the result and a CSV download.

![As prior visits rise from zero to three or more, the early return rate rises from 8.12% to 26.45%, while the share of all returns falls from 79.89% to 3.78%.](report/prior-visits.svg)

## The question

If a hospital team were reviewing discharge transitions, which groups would account for the most early readmissions? Would the same groups also have the highest rate? This project uses MySQL to examine a historical cohort of patients with diabetes from 130 US hospitals during 1999–2008.

## How many early returns would a review cover?

This project extends the tutorial with two analyses. The first tests how a minimum prior-visit requirement changes the number of records a team would review. The second checks whether differences in age mix explain the pattern.

| Review rule | Patients reviewed | Share of cohort | Early returns covered | Share of early returns | Returns outside review |
| --- | ---: | ---: | ---: | ---: | ---: |
| All patients | 69,973 | 100.00% | 6,277 | 100.00% | 0 |
| At least one prior stay | 8,191 | 11.71% | 1,262 | 20.11% | 5,015 |
| At least two prior stays | 2,397 | 3.43% | 515 | 8.20% | 5,762 |
| At least three prior stays | 896 | 1.28% | 237 | 3.78% | 6,040 |

Lowering the threshold from three prior stays to one includes **9.1 times as many patients** (8,191 versus 896). Coverage rises from **3.78% to 20.11%** of the 6,277 recorded early returns. Each row represents a separate retrospective scenario. The groups overlap. Coverage cannot tell us whether a review could have prevented the return. [Review coverage query results](results/review_coverage.csv)

**Age standardization.** Within each visit group, the SQL calculates four rates for ages 0–39, 40–59, 60–79 and 80–99. It weights those rates by each age band's share of all 69,973 patients. With the same age mix, rates still rose from **8.13%** with no previous stays to **26.16%** with at least three. The smallest of the 16 cells contained 68 patients. This calculation leaves differences in severity and other factors unadjusted. [Standardized rates](results/age_standardized.csv)

## Findings by patient group

| Inpatient visits in the prior year | Patients | Early returns | Return rate | Share of all early returns |
| --- | ---: | ---: | ---: | ---: |
| 0 | 61,782 | 5,015 | 8.12% | 79.89% |
| 1 | 5,794 | 747 | 12.89% | 11.90% |
| 2 | 1,501 | 278 | 18.52% | 4.43% |
| 3 or more | 896 | 237 | 26.45% | 3.78% |

**Prior use.** The rate in the highest-use group was 3.26 times the rate in the zero-visit group. A review restricted to patients with at least three previous stays would cover only 237 of 6,277 early returns. [View counts](results/prior_visits.csv)

**Primary diagnosis.** Injury and poisoning had the highest rate at 10.78% (506 of 4,694). Circulatory diagnoses accounted for the most early returns at 2,065 of 21,316 (9.69%). Diabetes was also above the known-diagnosis average at 9.12%. Ten patients had no recorded primary diagnosis. [Compare diagnoses](results/diagnosis.csv) · [Above-average groups](results/above_average.csv)

**Discharge destination.** The rate was 26.31% after transfer to rehabilitation and 6.95% after discharge home. Differences in severity, care needs and transfer coding could explain some of the gap. The query ranks the ten highest rates among codes with more than 100 patients. [View destinations](results/discharge.csv)

**Medication and testing.** Patients with a diabetes medication change had a 9.43% rate, compared with 8.59% for those without one. The rate was 8.39% with an HbA1c result and 9.10% without one. These are unadjusted comparisons. [Medication changes](results/medication_change.csv) · [HbA1c testing](results/a1c_testing.csv)

## What to investigate next

- Measure both the proportion of patients who return and the number of returns covered when evaluating a proposed follow-up program.
- Audit the distinction between transfers, planned visits and unplanned readmissions in current local records before comparing facilities.
- Repeat the analysis with recent dated encounters and adjustment for severity and case mix. Check whether results persist across sites and years.

## How the cohort was built

| Step | Rows remaining |
| --- | ---: |
| Source encounters | 101,766 |
| Keep the smallest encounter ID per patient | 71,518 |
| Exclude 1,084 deaths, 461 hospice discharges and 0 invalid discharges | 69,973 |

The smallest encounter ID is a proxy for the first stay because the public files omit timestamps. We apply exclusions **after** selecting one encounter per patient. A later visit cannot replace an excluded stay. The numerator counts only `readmitted = '<30'`. Both `>30` and `NO` remain in the denominator. [Cohort audit](results/cohort_flow.csv) · [Outcome counts](results/outcomes.csv)

The source covers 1999–2008. Returns outside the observed system may be missing. These descriptive associations cannot establish the effect of care decisions, classify a return as preventable or support individual clinical predictions.

## SQL walkthrough

| File | What to look for |
| --- | --- |
| [01_schema.sql](sql/01_schema.sql) | All 50 original fields, a patient and encounter index, and separate lookup tables for the three code systems |
| [02_cohort.sql](sql/02_cohort.sql) | CTEs, joins, missing values, ICD-9 grouping, medication and diagnosis bands, `RANK()` and `NTILE(4)` |
| [03_analysis.sql](sql/03_analysis.sql) | 19 aggregate queries, including review coverage, age standardization, `HAVING` and a correlated subquery for the rate among all other diagnoses |
| [04_checks.sql](sql/04_checks.sql) | 13 checks for row counts, eligibility, mapping coverage, outcome flags and the final cohort |

**Why report visit counts alongside quartiles?** Of 69,973 patients, 61,782 had no prior inpatient visits. Even the highest-use quartile contains 9,303 patients with zero visits. Ordering ties by encounter ID makes the split repeatable, but three quartiles still contain only zero-visit patients. The [quartiles](results/quartiles.csv) demonstrate the window function. Natural visit groups preserve those ties.

### Run with MySQL Workbench

1. If the project already contains `build/workbench.sql`, skip to step 2. For a Git checkout, run `python scripts/prepare.py` from the project folder. It downloads and verifies both UCI files and writes a self-contained import.
2. In Workbench, connect to a MySQL 8.0+ server where the schema `readmission_uci296` does not exist. Choose **File → Run SQL Script** and select `build/workbench.sql`. Run it once and refresh Schemas. It creates the database, loads the original rows and builds the analysis tables. It uses batched inserts, so no CSV wizard or server file access is required.
3. Use **File → Open SQL Script** to open [sql/03_analysis.sql](sql/03_analysis.sql). Run the full script or run the `USE` statement and a query of interest. Run [sql/04_checks.sql](sql/04_checks.sql) to confirm all 13 failure counts are zero.

If you already imported this release, reuse the schema and run step 3. For a fresh rebuild, the isolated option below leaves your existing schema alone.

### Reproduce everything locally

The automated path uses Python 3.10+ with only the standard library, and a local MySQL Server distribution containing both `mysql` and `mysqld`. Tested on Windows with Python 3.15 and MySQL Community Server 26.7. No existing database login is needed.

```powershell
python scripts/run.py
python -m unittest discover -s tests -v
```

The runner builds the same Workbench import, starts a temporary MySQL instance with TCP disabled, runs the SQL checks, exports 20 aggregate CSVs and regenerates the HTML report. It removes its temporary database on exit. The Python tests independently recompute the principal statistics from source rows and check SQL quoting, archive integrity and which aggregates enter the report.

For optional browser checks, run `node tests/report.cjs` with Playwright and Chromium available. Set `CHROMIUM_PATH` to use an installed Chrome or Chromium executable. The tests exercise the offline report at eight viewport sizes, check nine CSV downloads, and write screenshots and a print preview to `build/review-qa/`.

If the binaries are in a custom location, supply `--mysql-bin` to the runner, for example `python scripts/run.py --mysql-bin "D:/MySQL/bin"`. To refresh only the HTML and README chart from existing results, run `python scripts/build_report.py`.

The included PDF is ready to share. To regenerate it, install the optional dependency with `python -m pip install "reportlab>=4,<5"` and run `python scripts/brief.py`. The SQL, HTML and test workflows run independently of ReportLab.

## Sources and attribution

- Clore, J., Cios, K., DeShazo, J., & Strack, B. (2014). [Diabetes 130-US Hospitals for Years 1999–2008](https://doi.org/10.24432/C5230J). UCI Machine Learning Repository. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project cleans, filters, groups and aggregates that release.
- Strack et al. (2014). [Original study on HbA1c measurement and readmission](https://doi.org/10.1155/2014/781670).
- The project follows [Informessor’s tutorial](https://www.youtube.com/watch?v=GL9xdZ2UyPk) and [Sharif Athar’s companion project](https://github.com/SharifAthar/hospital_readmission_risk_analysis). The implementation recalculates all results. The diagnosis ranking differs from the tutorial summary because injury and poisoning has the highest observed rate in the query output.
- The offline report embeds [Public Sans](https://github.com/uswds/public-sans) under the [SIL Open Font License](report/OFL.txt).
