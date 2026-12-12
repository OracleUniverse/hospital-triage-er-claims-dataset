# Benchmark Baseline & Quickstart (DuckDB + Claims Anomaly AUC)

Run all 3 analytical queries below in under 1 second on the free 100K sample (`output_sample/en`):

```bash
pip install duckdb pandas pyarrow
python quickstart_duckdb.py output_sample/en
```

---

## 1. Three Copy-Paste DuckDB SQL Queries

### A. ED Wait Time by Shift Bed-Occupancy Quartile
```sql
WITH q AS (
    SELECT NTILE(4) OVER (ORDER BY s.bed_occupancy_pct) AS occ_quartile,
           s.bed_occupancy_pct, e.wait_time_min
    FROM 'output_sample/en/er_encounters.parquet' e
    JOIN 'output_sample/en/staff_shifts.parquet' s ON e.shift_id = s.shift_id
)
SELECT occ_quartile,
       ROUND(MIN(bed_occupancy_pct), 1) AS min_occ_pct,
       ROUND(MAX(bed_occupancy_pct), 1) AS max_occ_pct,
       ROUND(AVG(wait_time_min), 2)     AS avg_wait_min,
       COUNT(*)                         AS visits
FROM q GROUP BY 1 ORDER BY 1;
```

### B. Revenue Cycle Days in A/R & Allowed Ratio by Payer
```sql
SELECT p.insurance_tier,
       COUNT(*) AS claims,
       ROUND(AVG(DATE_DIFF('day', c.submitted_ts_utc, c.adjudicated_ts_utc)), 2) AS avg_days_ar,
       ROUND(SUM(c.allowed_amount_usd) / NULLIF(SUM(c.billed_amount_usd), 0), 3) AS allowed_ratio
FROM 'output_sample/en/claims_billing.parquet' c
JOIN 'output_sample/en/er_encounters.parquet' e ON c.encounter_id = e.encounter_id
JOIN 'output_sample/en/patients.parquet' p ON e.patient_id = p.patient_id
GROUP BY 1 ORDER BY 2 DESC;
```

### C. Cross-Table Phantom ICU Detection (`SYN-CPT-99291`)
```sql
SELECT e.disposition,
       COUNT(*)                                     AS icu_claim_lines,
       SUM(c.is_injected_anomaly)                   AS anomalies,
       ROUND(100.0 * AVG(c.is_injected_anomaly), 2) AS anomaly_pct
FROM 'output_sample/en/claims_billing.parquet' c
JOIN 'output_sample/en/er_encounters.parquet' e ON c.encounter_id = e.encounter_id
WHERE c.procedure_code_synth = 'SYN-CPT-99291'
GROUP BY 1 ORDER BY 2 DESC;
```

---

## 2. Claims Anomaly Detection Baseline (Zero-Leakage Proof)

Evaluated on `output_sample/en/claims_billing.parquet` (45,000 claim lines; 70/30 stratified split, L2-regularized Logistic Regression):

| Feature Scope | Columns Used | Test ROC-AUC |
| :--- | :--- | :---: |
| **Single-Table Only** (`claims_billing`) | `service_category`, `claim_status`, `billed_amount_usd`, `allowed_amount_usd` | **0.6691** |
| **Cross-Table Join** (`claims` + `er_encounters` + dup count) | Adds `disposition`, `triage_acuity_esi`, `diagnosis_code_synth`, `service_category × disposition` interaction, and per-encounter service duplicate flag | **0.9264** |

Because `is_injected_anomaly` has overlapping price distributions and spans `Paid`, `Pending Review`, and `Denied - Duplicate` (with clean `Denied - Duplicate` rows also present), single-table heuristics fail while cross-table clinical-billing joins recover high precision.
