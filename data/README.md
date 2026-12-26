# Source data and field guide

The two CSV files come from [UCI dataset 296](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008). John Clore, Krzysztof Cios, Jon DeShazo and Beata Strack released the dataset in 2014 under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The persistent identifier is [10.24432/C5230J](https://doi.org/10.24432/C5230J).

Run `python scripts/prepare.py` from the project root to fetch the [source archive](https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip) when absent. The script checks each CSV against its SHA-256 digest before writing SQL. For offline use, keep the original ZIP at `data/uci-296.zip`. The archive and generated SQL file contain row-level data and are excluded from Git. Aggregate tables live in `results/`.

## Main transformations

| Source | Interpretation and treatment |
| --- | --- |
| `diabetic_data.csv` | One row per encounter. Load all columns into `raw_encounters`. Preserve raw text and use a separate table for the cleaned cohort. |
| `IDS_mapping.csv` | Three separate sections describe admission type, discharge disposition and admission source. Split by header, trim whitespace and preserve code labels. Display literal `NULL` descriptions as “Unspecified”. |
| `patient_nbr`, `encounter_id` | Group on the patient identifier and select the smallest encounter ID. Dates are unavailable, so ordering is approximate. |
| `discharge_disposition_id` | Exclude death (11, 19, 20, 21), hospice (13, 14) and invalid status (26). Unspecified and unmapped codes 18 and 25 remain visible. |
| `race`, `payer_code`, `medical_specialty`, `diag_1`–`diag_3` | Convert question marks to SQL nulls. Normalize unknown gender to null. Omit weight in the analysis table because 98,569 of 101,766 source values (96.86%) are missing. |
| `age` | Use the recorded ten-year interval for display. Its midpoint is a sort key, never an exact patient age. |
| `number_inpatient` | Inpatient visits in the preceding year. Analyze 0, 1, 2 and 3+ stays. |
| `num_medications`, `number_diagnoses` | Group counts into 0–10, 11–20, 21+ medications and 1–5, 6–9, 10+ diagnoses. These descriptive bands have no clinical validation. |
| `change` | `Ch` indicates a diabetes medication change and `No` indicates none. The field alone does not establish when the change occurred. |
| `A1Cresult` | Keep `None`, `Norm`, `>7` and `>8` as the four distinct source categories. The binary comparison combines the three recorded results. |
| `readmitted` | `<30` is an early return. All rates use patients in the displayed group as the denominator. Shares of returns use all 6,277 recorded early returns. |

## Primary diagnosis groups

Use the three-digit numeric ICD-9 prefix when available. Codes beginning with 250 include decimal subtypes. Keep nonnumeric E/V codes in Other. Missing primary diagnoses remain null and only leave the diagnosis analyses.

| Prefix | Group |
| --- | --- |
| 250 | Diabetes |
| 390–459 | Circulatory |
| 460–519 | Respiratory |
| 520–579 | Digestive |
| 580–629 | Genitourinary |
| 800–999 | Injury and poisoning |
| All other recorded codes | Other |

The simplified grouping follows the tutorial and does not cover the entire ICD-9 taxonomy as separate categories. See [02_cohort.sql](../sql/02_cohort.sql) for the exact rules.
