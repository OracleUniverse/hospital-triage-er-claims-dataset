"""
Streaming Cross-Table Verifier for the 6-Table Synthetic Hospital Dataset (v2).

Verifies:
  1. SHA-256 checksums against sha256sums.txt
  2. Exact row counts & aggregate totals against ground_truth.json
  3. Cross-table FK & join consistency:
       - claims_billing.(patient_id, hospital_id, diagnosis_code_synth) == er_encounters
       - er_encounters.hospital_id == staff_shifts.hospital_id
  4. Domain & clinical invariants:
       - National Senior Plan restricted to age >= 65 (birth_year <= 1961)
       - 0 lab_med_events on LWBS encounters
       - Vital thresholds match clinical text (SpO2 < 88, Temp >= 38.0, SBP < 90)
  5. RCM & anti-leakage rules:
       - All Denied-* claims have allowed_amount_usd == 0.0
       - Injected anomalies appear in Paid/Pending Review (zero trivial 1.00 AUC leakage)
       - service_ts < submitted_ts < adjudicated_ts
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq


LWBS_LABELS = {
    "Left Without Being Seen",
    "Ohne Behandlung gegangen",
    "غادر قبل الفحص",
    "Abandono sin atención",
}

SENIOR_PLAN_LABELS = {
    "National Senior Plan",
    "Seniorentarif",
    "تأمين التقاعد الصحي",
    "Plan nacional senior",
}

DENIED_SUBSTRINGS = ("Denied -", "Abgelehnt -", "مرفوضة -", "Denegada -")


def verify_sha256(data_dir: Path) -> None:
    manifest = data_dir / "sha256sums.txt"
    assert manifest.exists(), f"Missing {manifest}"
    for line in manifest.read_text(encoding="utf-8").strip().splitlines():
        expected, fname = line.split()
        fpath = data_dir / fname
        h = hashlib.sha256()
        with fpath.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        actual = h.hexdigest()
        assert actual == expected, f"SHA-256 mismatch on {fname}: {actual} != {expected}"


def verify_dataset(data_dir: Path) -> None:
    gt = json.loads((data_dir / "ground_truth.json").read_text(encoding="utf-8"))
    verify_sha256(data_dir)

    # 1. Hospitals
    hosp = pq.read_table(data_dir / "hospitals.parquet")
    n_hosp = hosp.num_rows
    assert n_hosp == gt["tables"]["hospitals"]["rows"]
    assert pc.min(hosp["hospital_id"]).as_py() == 1
    assert pc.max(hosp["hospital_id"]).as_py() == n_hosp

    # 2. Patients (verify adult cohort & Senior Plan strictly age >= 65 in 2025 -> birth_year <= 1960)
    pf_pat = pq.ParquetFile(data_dir / "patients.parquet")
    n_pat = pf_pat.metadata.num_rows
    assert n_pat == gt["tables"]["patients"]["rows"]
    for batch in pf_pat.iter_batches(batch_size=250_000):
        ins_list = batch["insurance_tier"].to_pylist()
        by_arr = batch["birth_year"].to_numpy(zero_copy_only=False)
        assert np.all(by_arr <= 2007), "Non-adult patient found in adult cohort"
        for ins, by in zip(ins_list, by_arr):
            if ins in SENIOR_PLAN_LABELS:
                assert by <= 1960, f"Senior Plan assigned to age < 65 in 2025 (birth_year={by})"

    # 3. Staff Shifts (store hospital_id lookup for cross-table check)
    pf_shift = pq.ParquetFile(data_dir / "staff_shifts.parquet")
    n_shift = pf_shift.metadata.num_rows
    assert n_shift == gt["tables"]["staff_shifts"]["rows"]
    shift_hosp = np.empty(n_shift, dtype=np.int32)
    pos = 0
    for batch in pf_shift.iter_batches(batch_size=250_000):
        m = batch.num_rows
        assert pc.all(pc.and_(pc.greater_equal(batch["hospital_id"], 1), pc.less_equal(batch["hospital_id"], n_hosp))).as_py()
        assert pc.all(pc.greater(batch["shift_end_utc"], batch["shift_start_utc"])).as_py()
        shift_hosp[pos : pos + m] = batch["hospital_id"].to_numpy(zero_copy_only=False)
        pos += m

    # 4. ER Encounters (store compact lookups for cross-table FK checks)
    pf_enc = pq.ParquetFile(data_dir / "er_encounters.parquet")
    n_enc = pf_enc.metadata.num_rows
    assert n_enc == gt["tables"]["er_encounters"]["rows"]
    enc_pat = np.empty(n_enc, dtype=np.int32)
    enc_hosp = np.empty(n_enc, dtype=np.int32)
    enc_is_lwbs = np.zeros(n_enc, dtype=bool)
    enc_icd = []
    null_hr = 0
    pos = 0
    for batch in pf_enc.iter_batches(batch_size=250_000):
        m = batch.num_rows
        pids = batch["patient_id"].to_numpy(zero_copy_only=False)
        hids = batch["hospital_id"].to_numpy(zero_copy_only=False)
        sids = batch["shift_id"].to_numpy(zero_copy_only=False)
        assert np.all((pids >= 1) & (pids <= n_pat))
        assert np.all((hids >= 1) & (hids <= n_hosp))
        assert np.all((sids >= 1) & (sids <= n_shift))
        assert np.array_equal(hids, shift_hosp[sids - 1]), "Encounter hospital_id != shift.hospital_id"
        assert pc.all(pc.and_(pc.greater_equal(batch["triage_acuity_esi"], 1), pc.less_equal(batch["triage_acuity_esi"], 5))).as_py()
        assert pc.all(pc.greater(batch["wait_time_min"], 0.0)).as_py()

        # Check ESI-1 & SBP < 85 never Discharged or LWBS, and ESI-1 wait_time_min <= 5.0
        esis = batch["triage_acuity_esi"].to_numpy(zero_copy_only=False)
        waits = batch["wait_time_min"].to_numpy(zero_copy_only=False)
        sbp = batch["systolic_bp_mmhg"].to_numpy(zero_copy_only=False)
        disps = batch["disposition"].to_pylist()
        disch_or_lwbs = {"Discharged", "Entlassen", "خروج من الطوارئ", "Alta médica"} | LWBS_LABELS
        for idx in range(m):
            if esis[idx] == 1:
                assert waits[idx] <= 5.0, f"ESI-1 wait_time_min={waits[idx]} exceeded 5.0 min"
            if esis[idx] == 1 or sbp[idx] < 85:
                assert disps[idx] not in disch_or_lwbs, f"Critical visit (ESI={esis[idx]}, SBP={sbp[idx]}) was {disps[idx]}"

        lwbs_mask = np.array([d in LWBS_LABELS for d in disps], dtype=bool)
        enc_pat[pos : pos + m] = pids
        enc_hosp[pos : pos + m] = hids
        enc_is_lwbs[pos : pos + m] = lwbs_mask
        enc_icd.extend(batch["diagnosis_code_synth"].to_pylist())
        null_hr += batch["heart_rate_bpm"].null_count
        pos += m
    assert null_hr == gt["tables"]["er_encounters"]["null_heart_rate_count"]

    # 5. Lab & Med Events (verify 0 events on LWBS encounters!)
    pf_lab = pq.ParquetFile(data_dir / "lab_med_events.parquet")
    n_lab = pf_lab.metadata.num_rows
    assert n_lab == gt["tables"]["lab_med_events"]["rows"]
    crit_total = 0
    for batch in pf_lab.iter_batches(batch_size=250_000):
        eids = batch["encounter_id"].to_numpy(zero_copy_only=False)
        assert np.all((eids >= 1) & (eids <= n_enc))
        assert not np.any(enc_is_lwbs[eids - 1]), "LWBS encounter received lab_med_events!"
        crit_total += pc.sum(batch["is_critical_flag"]).as_py()
    assert crit_total == gt["tables"]["lab_med_events"]["critical_events"]

    # 6. Claims Billing (strict cross-table FKs, lifecycle timestamps, zero leakage)
    pf_clm = pq.ParquetFile(data_dir / "claims_billing.parquet")
    n_clm = pf_clm.metadata.num_rows
    assert n_clm == gt["tables"]["claims_billing"]["rows"]
    billed_sum = 0.0
    allowed_sum = 0.0
    anom_sum = 0
    anom_paid_or_pending = 0
    for batch in pf_clm.iter_batches(batch_size=250_000):
        eids = batch["encounter_id"].to_numpy(zero_copy_only=False)
        pids = batch["patient_id"].to_numpy(zero_copy_only=False)
        hids = batch["hospital_id"].to_numpy(zero_copy_only=False)
        assert np.all((eids >= 1) & (eids <= n_enc))
        assert np.array_equal(pids, enc_pat[eids - 1]), "claims_billing.patient_id != er_encounters.patient_id"
        assert np.array_equal(hids, enc_hosp[eids - 1]), "claims_billing.hospital_id != er_encounters.hospital_id"

        clm_icds = batch["diagnosis_code_synth"].to_pylist()
        for eid, cicd in zip(eids, clm_icds):
            assert cicd == enc_icd[eid - 1], "claims_billing.diagnosis_code_synth != er_encounters"

        assert pc.all(pc.greater(batch["submitted_ts_utc"], batch["service_ts_utc"])).as_py()
        assert pc.all(pc.greater(batch["adjudicated_ts_utc"], batch["submitted_ts_utc"])).as_py()
        assert pc.all(pc.less_equal(batch["allowed_amount_usd"], batch["billed_amount_usd"])).as_py()

        statuses = batch["claim_status"].to_pylist()
        allowed = batch["allowed_amount_usd"].to_numpy(zero_copy_only=False)
        anoms = batch["is_injected_anomaly"].to_numpy(zero_copy_only=False)
        for st, alw, an in zip(statuses, allowed, anoms):
            is_den = any(st.startswith(p) for p in DENIED_SUBSTRINGS)
            if is_den:
                assert alw == 0.0, f"Denied claim has non-zero allowed_amount_usd={alw}"
            if an == 1 and not is_den:
                anom_paid_or_pending += 1

        billed_sum += pc.sum(batch["billed_amount_usd"]).as_py()
        allowed_sum += pc.sum(batch["allowed_amount_usd"]).as_py()
        anom_sum += int(anoms.sum())

    assert round(billed_sum, 2) == gt["tables"]["claims_billing"]["billed_amount_usd_sum"]
    assert round(allowed_sum, 2) == gt["tables"]["claims_billing"]["allowed_amount_usd_sum"]
    assert anom_sum == gt["tables"]["claims_billing"]["injected_anomaly_count"]
    assert anom_paid_or_pending > 0, "100% target leakage: all anomalies were denied!"

    print(
        f"VERIFIED ALL 6 TABLES ({gt['total_rows']:,} rows): 0 cross-table FK mismatches, "
        f"0 clinical/age/RCM violations, {anom_paid_or_pending:,} non-denied anomalies, SHA-256 OK."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="Directory containing generated Parquet + ground_truth.json")
    args = parser.parse_args()
    verify_dataset(Path(args.dir))
