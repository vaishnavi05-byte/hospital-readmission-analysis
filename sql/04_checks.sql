USE readmission_uci296;

-- result: checks
-- Each row should return zero. Check both the raw snapshot and transformations.
SELECT 'raw_row_count' AS test, ABS(CAST(COUNT(*) AS SIGNED) - 101766) AS failures
FROM raw_encounters
UNION ALL
SELECT 'unique_patients', COUNT(*) - COUNT(DISTINCT patient_nbr) FROM cohort
UNION ALL
SELECT 'missing_index_visits', COUNT(DISTINCT r.patient_nbr)
FROM raw_encounters r LEFT JOIN index_visits i ON r.patient_nbr = i.patient_nbr
WHERE i.patient_nbr IS NULL
UNION ALL
SELECT 'smaller_id_available', COUNT(*) FROM index_visits i
JOIN raw_encounters r ON i.patient_nbr = r.patient_nbr AND r.encounter_id < i.encounter_id
UNION ALL
SELECT 'exclusion_leak', COUNT(*) FROM cohort
WHERE discharge_disposition_id IN (11,13,14,19,20,21,26)
UNION ALL
SELECT 'eligible_missing_or_extra', COUNT(*) FROM index_visits i
LEFT JOIN cohort c ON c.encounter_id = i.encounter_id
WHERE (i.eligibility = 'Include') <> (c.encounter_id IS NOT NULL)
UNION ALL
SELECT 'unmapped_ids', COUNT(*) FROM raw_encounters r
LEFT JOIN admission_types t ON t.id = r.admission_type_id
LEFT JOIN discharge_codes d ON d.id = r.discharge_disposition_id
LEFT JOIN admission_sources s ON s.id = r.admission_source_id
WHERE t.id IS NULL OR d.id IS NULL OR s.id IS NULL
UNION ALL
SELECT 'missing_markers', COUNT(*) FROM cohort
WHERE '?' IN (race, payer_code, medical_specialty, diag_1, diag_2, diag_3)
UNION ALL
SELECT 'invalid_label', COUNT(*) FROM cohort
WHERE early_return <> (readmitted = '<30') OR readmitted NOT IN ('NO','<30','>30')
UNION ALL
SELECT 'diagnosis_mapping', COUNT(*) FROM cohort
WHERE (diag_1 IS NULL) <> (diagnosis_group IS NULL)
   OR (diag_1 LIKE '250%') <> (diagnosis_group = 'Diabetes')
UNION ALL
SELECT 'age_midpoint', COUNT(*) FROM cohort
WHERE age <> CONCAT('[', age_midpoint - 5, '-', age_midpoint + 5, ')')
UNION ALL
SELECT 'cohort_snapshot', ABS(CAST(COUNT(*) AS SIGNED) - 69973) FROM cohort
UNION ALL
SELECT 'early_return_snapshot', ABS(SUM(early_return) - 6277) FROM cohort;
