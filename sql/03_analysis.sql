-- Open this file after importing build/workbench.sql. Each block stands alone.
-- Run all for separate result grids. Python uses the result comments as CSV names.
USE readmission_uci296;

-- result: cohort_flow
-- How many records are lost at each decision?
SELECT (SELECT COUNT(*) FROM raw_encounters) AS raw_encounters,
       (SELECT COUNT(*) FROM raw_encounters) - COUNT(*) AS repeat_encounters,
       COUNT(*) AS index_visits,
       SUM(eligibility = 'Death') AS deaths,
       SUM(eligibility = 'Hospice') AS hospice,
       SUM(eligibility = 'Invalid') AS invalid_discharge,
       SUM(eligibility = 'Include') AS patients
FROM index_visits;

-- result: missingness
-- Measure missingness before removing columns or encounters.
WITH counts AS (
    SELECT COUNT(*) AS encounters, SUM(weight = '?') AS missing_weight,
           SUM(payer_code = '?') AS missing_payer, SUM(medical_specialty = '?') AS missing_specialty,
           SUM(race = '?') AS missing_race, SUM(diag_1 = '?') AS missing_primary,
           SUM(diag_2 = '?') AS missing_secondary, SUM(diag_3 = '?') AS missing_third
    FROM raw_encounters
)
SELECT counts.*, ROUND(100 * missing_weight / encounters, 2) AS missing_weight_pct,
       ROUND(100 * missing_payer / encounters, 2) AS missing_payer_pct,
       ROUND(100 * missing_specialty / encounters, 2) AS missing_specialty_pct
FROM counts;

-- result: overview
-- Only '<30' counts as an early return. Each patient contributes once.
SELECT COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct,
       SUM(diagnosis_group IS NULL) AS missing_primary
FROM cohort;

-- result: outcomes
SELECT readmitted AS outcome, COUNT(*) AS patients,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM cohort
GROUP BY readmitted
ORDER BY patients DESC;

-- result: prior_visits
-- Use natural counts to avoid dividing ties across arbitrary quartiles.
WITH history AS (
    SELECT LEAST(number_inpatient, 3) AS lower_bound, early_return FROM cohort
)
SELECT CASE WHEN lower_bound = 3 THEN '3+' ELSE CAST(lower_bound AS CHAR) END AS prior_visits,
       COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct,
       ROUND(100 * SUM(early_return) / SUM(SUM(early_return)) OVER (), 2) AS share_of_returns_pct
FROM history
GROUP BY lower_bound
ORDER BY lower_bound;

-- result: age
SELECT age, age_midpoint, COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY age, age_midpoint
ORDER BY age_midpoint;

-- result: admission_type
SELECT admission_type, COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY admission_type
ORDER BY patients DESC, admission_type;

-- result: admission_source
SELECT admission_source, COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY admission_source
ORDER BY patients DESC, admission_source;

-- result: diagnosis
-- Use only known primary diagnoses here and for the comparison below.
SELECT diagnosis_group, COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
WHERE diagnosis_group IS NOT NULL
GROUP BY diagnosis_group
ORDER BY AVG(early_return) DESC, diagnosis_group;

-- result: above_average
-- Compare unrounded rates. The correlated subquery counts the complement
-- of each diagnosis group to provide a separate leave-one-group-out rate.
WITH known AS (
    SELECT diagnosis_group, early_return FROM cohort WHERE diagnosis_group IS NOT NULL
)
SELECT k.diagnosis_group, COUNT(*) AS patients, SUM(k.early_return) AS early_returns,
       ROUND(100 * AVG(k.early_return), 2) AS rate_pct,
       (SELECT ROUND(100 * AVG(early_return), 2) FROM known) AS overall_known_pct,
       (SELECT ROUND(100 * AVG(o.early_return), 2)
        FROM known o WHERE o.diagnosis_group <> k.diagnosis_group) AS rest_pct
FROM known k
GROUP BY k.diagnosis_group
HAVING AVG(k.early_return) > (SELECT AVG(early_return) FROM known)
ORDER BY AVG(k.early_return) DESC;

-- result: discharge
-- Match the tutorial's >100 cutoff and top ten. This is a partial table.
SELECT discharge_disposition_id AS code, discharge, COUNT(*) AS patients,
       SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY discharge_disposition_id, discharge
HAVING COUNT(*) > 100
ORDER BY AVG(early_return) DESC, code
LIMIT 10;

-- result: medication_change
SELECT CASE WHEN medication_change = 'Ch' THEN 'Changed' ELSE 'Unchanged' END AS change_status,
       COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY medication_change
ORDER BY patients DESC;

-- result: a1c
SELECT A1Cresult AS a1c_result, COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY A1Cresult
ORDER BY FIELD(A1Cresult, 'None', 'Norm', '>7', '>8');

-- result: a1c_testing
SELECT IF(A1Cresult = 'None', 'No result', 'Result recorded') AS testing,
       COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY testing
ORDER BY patients DESC;

-- result: complexity
SELECT medication_band, diagnosis_band,
       COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM cohort
GROUP BY medication_band, diagnosis_band
ORDER BY FIELD(medication_band, '0-10', '11-20', '21+'),
         FIELD(diagnosis_band, '1-5', '6-9', '10+');

-- result: medication_ranks
-- How many people share the maximum medication count within each age band?
SELECT age_midpoint, MAX(num_medications) AS max_medications,
       SUM(med_rank = 1) AS tied_at_max, COUNT(*) AS patients
FROM patient_ranks
GROUP BY age_midpoint
ORDER BY age_midpoint;

-- result: quartiles
SELECT utilization_quartile, MIN(number_inpatient) AS fewest_prior,
       MAX(number_inpatient) AS most_prior, SUM(number_inpatient = 0) AS no_prior,
       COUNT(*) AS patients, SUM(early_return) AS early_returns,
       ROUND(100 * SUM(early_return) / COUNT(*), 2) AS rate_pct
FROM patient_ranks
GROUP BY utilization_quartile
ORDER BY utilization_quartile;

-- result: review_coverage
-- Portfolio extension 1. Suppose a review includes all patients with at least
-- k prior inpatient visits. Each row is a separate retrospective scenario.
-- Never sum these overlapping groups or equate coverage with prevention.
-- Aggregate the cohort once. Apply cumulative sums to the four buckets only.
WITH buckets AS (
    SELECT LEAST(number_inpatient, 3) AS visits,
           COUNT(*) AS patients, SUM(early_return) AS early_returns
    FROM cohort
    GROUP BY visits
), thresholds AS (
    SELECT 0 AS minimum_prior UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3
), scenarios AS (
    SELECT minimum_prior,
           SUM(COALESCE(patients, 0)) OVER at_least AS patients,
           SUM(COALESCE(early_returns, 0)) OVER at_least AS early_returns,
           SUM(patients) OVER () AS n, SUM(early_returns) OVER () AS events
    FROM thresholds LEFT JOIN buckets ON visits = minimum_prior
    WINDOW at_least AS (ORDER BY minimum_prior DESC ROWS UNBOUNDED PRECEDING)
)
SELECT minimum_prior, patients, ROUND(100 * patients / n, 2) AS cohort_pct,
       early_returns, ROUND(100 * early_returns / NULLIF(patients, 0), 2) AS rate_pct,
       ROUND(100 * early_returns / NULLIF(events, 0), 2) AS coverage_pct,
       events - early_returns AS returns_outside_group
FROM scenarios
ORDER BY minimum_prior;

-- result: age_standardized
-- Portfolio extension 2. Would the same pattern hold if each prior-use group
-- had the full cohort's age distribution? Directly standardize four broad bands.
WITH stratified AS (
    SELECT LEAST(number_inpatient, 3) AS prior_min,
           CASE WHEN age_midpoint < 40 THEN 1 WHEN age_midpoint < 60 THEN 2
                WHEN age_midpoint < 80 THEN 3 ELSE 4 END AS age_stratum,
           early_return
    FROM cohort
), cells AS (
    SELECT prior_min, age_stratum, COUNT(*) AS n, SUM(early_return) AS events,
           SUM(COUNT(*)) OVER (PARTITION BY age_stratum) AS age_total,
           SUM(COUNT(*)) OVER () AS cohort_total
    FROM stratified
    GROUP BY prior_min, age_stratum
)
SELECT CASE WHEN prior_min = 3 THEN '3+' ELSE CAST(prior_min AS CHAR) END AS prior_visits,
       SUM(n) AS patients, SUM(events) AS early_returns,
       ROUND(100 * SUM(events) / SUM(n), 2) AS rate_pct,
       COUNT(*) AS age_bands, MIN(n) AS smallest_cell,
       CASE WHEN COUNT(*) = 4 THEN
            ROUND(100 * SUM(1.000000000 * events * age_total / n) / MAX(cohort_total), 2)
       END AS standardized_pct
FROM cells
GROUP BY prior_min
ORDER BY prior_min;
