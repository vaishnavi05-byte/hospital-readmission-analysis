-- MySQL 8.0+ | Start in a new schema. Intentionally no DROP or REPLACE.
-- The build script follows this schema with inserts from the two UCI CSVs.
CREATE DATABASE readmission_uci296 CHARACTER SET utf8mb4;
USE readmission_uci296;

-- The mapping file has three sections. Their numeric codes overlap.
CREATE TABLE admission_types (
    id TINYINT UNSIGNED PRIMARY KEY,
    description VARCHAR(160) NOT NULL
);
CREATE TABLE discharge_codes LIKE admission_types;
CREATE TABLE admission_sources LIKE admission_types;

-- Retain all 50 fields, including the original '?' placeholders.
-- Keep ICD-9 codes as strings so decimal codes and V/E prefixes survive import.
CREATE TABLE raw_encounters (
    encounter_id INT UNSIGNED PRIMARY KEY,
    patient_nbr INT UNSIGNED NOT NULL,
    race VARCHAR(32) NOT NULL,
    gender VARCHAR(20) NOT NULL,
    age VARCHAR(12) NOT NULL,
    weight VARCHAR(12) NOT NULL,
    admission_type_id TINYINT UNSIGNED NOT NULL,
    discharge_disposition_id TINYINT UNSIGNED NOT NULL,
    admission_source_id TINYINT UNSIGNED NOT NULL,
    time_in_hospital TINYINT UNSIGNED NOT NULL,
    payer_code VARCHAR(8) NOT NULL,
    medical_specialty VARCHAR(64) NOT NULL,
    num_lab_procedures SMALLINT UNSIGNED NOT NULL,
    num_procedures TINYINT UNSIGNED NOT NULL,
    num_medications SMALLINT UNSIGNED NOT NULL,
    number_outpatient SMALLINT UNSIGNED NOT NULL,
    number_emergency SMALLINT UNSIGNED NOT NULL,
    number_inpatient SMALLINT UNSIGNED NOT NULL,
    diag_1 VARCHAR(12) NOT NULL,
    diag_2 VARCHAR(12) NOT NULL,
    diag_3 VARCHAR(12) NOT NULL,
    number_diagnoses TINYINT UNSIGNED NOT NULL,
    max_glu_serum VARCHAR(8) NOT NULL,
    A1Cresult VARCHAR(8) NOT NULL,
    metformin VARCHAR(8) NOT NULL,
    repaglinide VARCHAR(8) NOT NULL,
    nateglinide VARCHAR(8) NOT NULL,
    chlorpropamide VARCHAR(8) NOT NULL,
    glimepiride VARCHAR(8) NOT NULL,
    acetohexamide VARCHAR(8) NOT NULL,
    glipizide VARCHAR(8) NOT NULL,
    glyburide VARCHAR(8) NOT NULL,
    tolbutamide VARCHAR(8) NOT NULL,
    pioglitazone VARCHAR(8) NOT NULL,
    rosiglitazone VARCHAR(8) NOT NULL,
    acarbose VARCHAR(8) NOT NULL,
    miglitol VARCHAR(8) NOT NULL,
    troglitazone VARCHAR(8) NOT NULL,
    tolazamide VARCHAR(8) NOT NULL,
    examide VARCHAR(8) NOT NULL,
    citoglipton VARCHAR(8) NOT NULL,
    insulin VARCHAR(8) NOT NULL,
    `glyburide-metformin` VARCHAR(8) NOT NULL,
    `glipizide-metformin` VARCHAR(8) NOT NULL,
    `glimepiride-pioglitazone` VARCHAR(8) NOT NULL,
    `metformin-rosiglitazone` VARCHAR(8) NOT NULL,
    `metformin-pioglitazone` VARCHAR(8) NOT NULL,
    `change` VARCHAR(4) NOT NULL,
    diabetesMed VARCHAR(4) NOT NULL,
    readmitted ENUM('NO', '>30', '<30') NOT NULL,
    INDEX ix_patient_encounter (patient_nbr, encounter_id)
);
