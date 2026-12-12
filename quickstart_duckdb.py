import sys, duckdb

data_dir = sys.argv[1] if len(sys.argv) > 1 else "output_sample/en"
con = duckdb.connect()

queries = {
    "1. Wait Time by Bed Occupancy Quartile": f"""
        WITH q AS (
            SELECT NTILE(4) OVER (ORDER BY s.bed_occupancy_pct) AS occ_quartile,
                   s.bed_occupancy_pct, e.wait_time_min
            FROM '{data_dir}/er_encounters.parquet' e
            JOIN '{data_dir}/staff_shifts.parquet' s ON e.shift_id = s.shift_id
        )
        SELECT occ_quartile, ROUND(MIN(bed_occupancy_pct), 1) AS min_occ,
               ROUND(MAX(bed_occupancy_pct), 1) AS max_occ,
               ROUND(AVG(wait_time_min), 2) AS avg_wait_min, COUNT(*) AS visits
        FROM q GROUP BY 1 ORDER BY 1
    """,
    "2. Days in A/R by Insurance Tier": f"""
        SELECT p.insurance_tier, COUNT(*) AS claims,
               ROUND(AVG(DATE_DIFF('day', c.submitted_ts_utc, c.adjudicated_ts_utc)), 2) AS avg_days_ar,
               ROUND(SUM(c.allowed_amount_usd) / NULLIF(SUM(c.billed_amount_usd), 0), 3) AS allowed_ratio
        FROM '{data_dir}/claims_billing.parquet' c
        JOIN '{data_dir}/er_encounters.parquet' e ON c.encounter_id = e.encounter_id
        JOIN '{data_dir}/patients.parquet' p ON e.patient_id = p.patient_id
        GROUP BY 1 ORDER BY 2 DESC
    """,
    "3. Cross-Table Phantom ICU Detection": f"""
        SELECT e.disposition, COUNT(*) AS icu_claim_lines,
               SUM(c.is_injected_anomaly) AS anomalies,
               ROUND(100.0 * AVG(c.is_injected_anomaly), 2) AS anomaly_pct
        FROM '{data_dir}/claims_billing.parquet' c
        JOIN '{data_dir}/er_encounters.parquet' e ON c.encounter_id = e.encounter_id
        WHERE c.procedure_code_synth = 'SYN-CPT-99291'
        GROUP BY 1 ORDER BY 2 DESC
    """,
}

for title, sql in queries.items():
    print(f"\n=== {title} ===")
    print(con.execute(sql).df().to_string(index=False))
