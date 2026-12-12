-- Hospital Triage, ER Flow & Claims Twin — Analytical Benchmark Queries (DuckDB SQL)
-- Run from inside any language subfolder (e.g., output_sample/en or output_full/en):
--   duckdb -c ".read ../../benchmark_queries.sql"

-- 1. Operational Bottleneck: Bed Occupancy vs. Mean ED Wait Time by Acuity (ESI)
SELECT
    e.triage_acuity_esi,
    ROUND(AVG(s.bed_occupancy_pct), 2) AS avg_occupancy_pct,
    ROUND(AVG(e.wait_time_min), 2)     AS avg_wait_min,
    ROUND(MAX(e.wait_time_min), 2)     AS max_wait_min,
    COUNT(*)                           AS encounter_count
FROM read_parquet('er_encounters.parquet') e
JOIN read_parquet('staff_shifts.parquet') s
  ON e.shift_id = s.shift_id
GROUP BY e.triage_acuity_esi
ORDER BY e.triage_acuity_esi;

-- 2. Cross-Table Anomaly Detection Baseline (Clinical Disposition vs. Billing)
SELECT
    c.service_category,
    e.disposition,
    COUNT(*)                                       AS claim_lines,
    SUM(c.is_injected_anomaly)                     AS anomaly_count,
    ROUND(100.0 * AVG(c.is_injected_anomaly), 2)   AS anomaly_rate_pct,
    ROUND(AVG(c.billed_amount_usd), 2)             AS avg_billed_usd
FROM read_parquet('claims_billing.parquet') c
JOIN read_parquet('er_encounters.parquet') e
  ON c.encounter_id = e.encounter_id
GROUP BY c.service_category, e.disposition
HAVING SUM(c.is_injected_anomaly) > 0
ORDER BY anomaly_count DESC
LIMIT 20;

-- 3. Revenue Cycle Management (RCM): Days in A/R and Denial Rate by Insurance Tier
SELECT
    p.insurance_tier,
    COUNT(*) AS total_claims,
    ROUND(AVG(DATE_DIFF('day', c.submitted_ts_utc, c.adjudicated_ts_utc)), 2) AS avg_days_in_ar,
    ROUND(SUM(c.billed_amount_usd), 2)  AS total_billed_usd,
    ROUND(SUM(c.allowed_amount_usd), 2) AS total_allowed_usd
FROM read_parquet('claims_billing.parquet') c
JOIN read_parquet('er_encounters.parquet') e
  ON c.encounter_id = e.encounter_id
JOIN read_parquet('patients.parquet') p
  ON e.patient_id = p.patient_id
GROUP BY p.insurance_tier
ORDER BY total_billed_usd DESC;

-- 4. Clinical Severity Coupling: Critical Lab/Med Rate & Vitals by Diagnosis
SELECT
    e.diagnosis_code_synth,
    COUNT(DISTINCT e.encounter_id)           AS encounters,
    ROUND(AVG(e.systolic_bp_mmhg), 1)        AS mean_sbp_mmhg,
    ROUND(AVG(e.spo2_pct), 1)                AS mean_spo2_pct,
    SUM(l.is_critical_flag)                  AS critical_events
FROM read_parquet('er_encounters.parquet') e
LEFT JOIN read_parquet('lab_med_events.parquet') l
  ON e.encounter_id = l.encounter_id
GROUP BY e.diagnosis_code_synth
ORDER BY critical_events DESC;

-- 5. Hospital Capacity & Trauma-Level Staffing Efficiency
SELECT
    h.trauma_level,
    COUNT(DISTINCT h.hospital_id)            AS hospitals,
    ROUND(AVG(s.nurses_on_duty), 2)          AS avg_nurses_per_shift,
    ROUND(AVG(s.physicians_on_duty), 2)      AS avg_physicians_per_shift,
    ROUND(AVG(s.bed_occupancy_pct), 2)       AS avg_bed_occupancy_pct
FROM read_parquet('staff_shifts.parquet') s
JOIN read_parquet('hospitals.parquet') h
  ON s.hospital_id = h.hospital_id
GROUP BY h.trauma_level
ORDER BY h.trauma_level;
