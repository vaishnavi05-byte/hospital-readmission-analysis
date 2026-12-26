-- Run after the UCI rows have loaded. These steps also run in the Workbench import.
USE readmission_uci296;

-- Dates are unavailable. Use the smallest ID as an index encounter proxy.
-- Choose the index BEFORE exclusions so a later visit cannot replace a death.
CREATE TABLE index_visits AS
WITH first_id AS (
    SELECT patient_nbr, MIN(encounter_id) AS encounter_id
    FROM raw_encounters
    GROUP BY patient_nbr
)
SELECT r.patient_nbr, r.encounter_id, r.discharge_disposition_id,
       CASE
         WHEN r.discharge_disposition_id IN (11,19,20,21) THEN 'Death'
         WHEN r.discharge_disposition_id IN (13,14) THEN 'Hospice'
         WHEN r.discharge_disposition_id = 26 THEN 'Invalid'
         ELSE 'Include'
       END AS eligibility
FROM first_id f
JOIN raw_encounters r USING (patient_nbr, encounter_id);

ALTER TABLE index_visits ADD PRIMARY KEY (patient_nbr), ADD UNIQUE (encounter_id);

-- The projection drops weight after profiling. The raw table stays intact.
-- 'None' in A1Cresult means no test recorded and remains a distinct category.
CREATE TABLE cohort AS
WITH cleaned AS (
    SELECT r.encounter_id, r.patient_nbr, r.age,
           CAST(SUBSTRING_INDEX(SUBSTRING(r.age, 2), '-', 1) AS UNSIGNED) + 5 AS age_midpoint,
           NULLIF(r.race, '?') AS race, NULLIF(r.gender, 'Unknown/Invalid') AS gender,
           NULLIF(r.payer_code, '?') AS payer_code,
           NULLIF(r.medical_specialty, '?') AS medical_specialty,
           NULLIF(r.diag_1, '?') AS diag_1, NULLIF(r.diag_2, '?') AS diag_2,
           NULLIF(r.diag_3, '?') AS diag_3,
           r.admission_type_id, r.discharge_disposition_id, r.admission_source_id,
           COALESCE(NULLIF(t.description, 'NULL'), 'Unspecified') AS admission_type,
           COALESCE(NULLIF(d.description, 'NULL'), 'Unspecified') AS discharge,
           COALESCE(NULLIF(s.description, 'NULL'), 'Unspecified') AS admission_source,
           r.time_in_hospital, r.num_lab_procedures, r.num_procedures,
           r.num_medications, r.number_diagnoses, r.number_inpatient,
           r.number_emergency, r.number_outpatient, r.A1Cresult,
           r.`change` AS medication_change, r.diabetesMed, r.readmitted,
           CASE WHEN r.readmitted = '<30' THEN 1 ELSE 0 END AS early_return
    FROM index_visits i
    JOIN raw_encounters r USING (encounter_id, patient_nbr)
    LEFT JOIN admission_types t ON t.id = r.admission_type_id
    LEFT JOIN discharge_codes d ON d.id = r.discharge_disposition_id
    LEFT JOIN admission_sources s ON s.id = r.admission_source_id
    WHERE i.eligibility = 'Include'
), coded AS (
    SELECT c.*,
           CASE WHEN diag_1 REGEXP '^[0-9]{3}([.]|$)'
                THEN CAST(LEFT(diag_1, 3) AS UNSIGNED) END AS icd9_prefix
    FROM cleaned c
)
SELECT coded.*,
       CASE
         WHEN diag_1 IS NULL THEN NULL
         WHEN icd9_prefix = 250 THEN 'Diabetes'
         WHEN icd9_prefix BETWEEN 390 AND 459 THEN 'Circulatory'
         WHEN icd9_prefix BETWEEN 460 AND 519 THEN 'Respiratory'
         WHEN icd9_prefix BETWEEN 520 AND 579 THEN 'Digestive'
         WHEN icd9_prefix BETWEEN 580 AND 629 THEN 'Genitourinary'
         WHEN icd9_prefix BETWEEN 800 AND 999 THEN 'Injury and poisoning'
         ELSE 'Other'
       END AS diagnosis_group,
       CASE WHEN num_medications <= 10 THEN '0-10'
            WHEN num_medications <= 20 THEN '11-20' ELSE '21+' END AS medication_band,
       CASE WHEN number_diagnoses <= 5 THEN '1-5'
            WHEN number_diagnoses <= 9 THEN '6-9' ELSE '10+' END AS diagnosis_band
FROM coded;

ALTER TABLE cohort ADD PRIMARY KEY (patient_nbr), ADD UNIQUE (encounter_id),
    ADD INDEX ix_diagnosis (diagnosis_group, early_return);

-- RANK preserves ties within age bands. NTILE needs an explicit tiebreaker.
-- With many zero counts, quartiles can split people with identical use.
CREATE VIEW patient_ranks AS
SELECT encounter_id, age_midpoint, num_medications, number_inpatient, early_return,
       RANK() OVER (PARTITION BY age_midpoint ORDER BY num_medications DESC) AS med_rank,
       NTILE(4) OVER (ORDER BY number_inpatient DESC, encounter_id) AS utilization_quartile
FROM cohort;
