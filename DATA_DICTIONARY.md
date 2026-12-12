# Data Dictionary — Synthetic Hospital Triage, Staffing, Clinical Events & Claims Dataset

This document defines the exact schema, Parquet/PyArrow data types, precision/scale, nullable rules, foreign keys, and cross-table integrity invariants across all **6 tables** (`en`, `ar`, `de`, `es`, and `multi` editions).

---

## Entity-Relationship Summary

```text
hospitals (hospital_id PK)
   ├──< staff_shifts (shift_id PK, hospital_id FK)
   ├──< er_encounters (encounter_id PK, patient_id FK, hospital_id FK, shift_id FK)
   │        ├──< lab_med_events (clinical_event_id PK, encounter_id FK)
   │        └──< claims_billing (claim_line_id PK, encounter_id FK, patient_id FK, hospital_id FK)
   └──< patients (patient_id PK)
```

---

## Table 1: `hospitals.parquet` *(Sample: 50 rows | Full: 250 rows)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `hospital_id` | `int32` | `1 .. N` | No | **PK** | Unique synthetic hospital identifier |
| `region_code` | `string` (UTF-8) | ISO-style region | No | — | Regional cluster code (e.g. `US-NE`, `DE-BY`, `JO-AM`, `ES-MD`) |
| `locale_code` | `string` (UTF-8) | BCP-47 | No | — | Locale tag (e.g. `en_US`, `de_DE`, `ar_JO`, `es_ES`) |
| `facility_name` | `string` (UTF-8) | Multilingual | No | — | Localized synthetic facility & city name |
| `bed_capacity` | `int32` | Integer | No | `> 0` | Total inpatient bed capacity |
| `icu_beds` | `int32` | Integer | No | `>= 8`, `< bed_capacity` | Intensive Care Unit bed count |
| `trauma_level` | `uint8` | `1`, `2`, or `3` | No | `1..3` | Designated trauma center level (`1` = highest) |

---

## Table 2: `patients.parquet` *(Sample: 5,000 rows | Full: 1,000,000 rows)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `patient_id` | `int32` | `1 .. N` | No | **PK** | Unique synthetic patient identifier |
| `home_hospital_id` | `int32` | `1 .. N` | No | **FK** → `hospitals.hospital_id` | Primary local hospital (~92% of visits occur locally) |
| `birth_year` | `int16` | `1933 .. 2007` | No | Adult cohort (`18–92` in 2025) | Year of birth |
| `sex` | `string` (UTF-8) | `F`, `M`, `U` | No | Enum | Administrative sex |
| `blood_group` | `string` (UTF-8) | ABO/Rh | No | Enum | `O+`, `A+`, `B+`, `AB+`, `O-`, `A-`, `B-`, `AB-` |
| `chronic_score` | `uint8` | `0 .. 10` | No | `0..10` | Composite chronic comorbidity index |
| `insurance_tier` | `string` (UTF-8) | Localized | No | Age-gated | `National Senior Plan` strictly restricted to `age >= 65` |

---

## Table 3: `staff_shifts.parquet` *(Sample: 4,500 rows / 30 days | Full: 273,750 rows / 365 days)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `shift_id` | `int64` | `1 .. N` | No | **PK** | Unique 8-hour shift identifier |
| `hospital_id` | `int32` | Integer | No | **FK** → `hospitals.hospital_id` | Facility running the shift |
| `shift_start_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | Monotonic per hospital | Shift start timestamp |
| `shift_end_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | `= shift_start_utc + 8h` | Shift end timestamp |
| `nurses_on_duty` | `uint8` | `4 .. 40` | No | `>= 4` | Active ER nurses (coupled to occupancy) |
| `physicians_on_duty` | `uint8` | `1 .. 14` | No | `>= 1` | Active ER attending physicians |
| `bed_occupancy_pct` | `float32` | 1 decimal (`25.0 .. 100.0`) | No | `%` | Facility bed occupancy with seasonal wave |

---

## Table 4: `er_encounters.parquet` *(Sample: 25,000 rows | Full: 5,000,000 rows)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `encounter_id` | `int64` | `1 .. N` | No | **PK** | Unique emergency department visit ID |
| `patient_id` | `int32` | Integer | No | **FK** → `patients.patient_id` | Zipfian repeat-visitor skew applied |
| `hospital_id` | `int32` | Integer | No | **FK** → `hospitals.hospital_id` | Facility of visit |
| `shift_id` | `int64` | Integer | No | **FK** → `staff_shifts.shift_id` | Active shift during arrival |
| `arrival_ts_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | Within `[shift_start, shift_end)` | Patient arrival timestamp |
| `triage_acuity_esi` | `uint8` | `1 .. 5` | No | CDC NHAMCS calibrated | Emergency Severity Index (`1` = Critical, `5` = Non-urgent) |
| `diagnosis_code_synth` | `string` (UTF-8) | `SYN-ICD10-*` | No | Scenario-aligned | Synthetic primary diagnosis code matched to clinical complaint |
| `chief_complaint` | `string` (UTF-8) | Localized text | No | Vital-consistent | Coherent clinical scenario + onset + context; vital thresholds strictly enforced |
| `wait_time_min` | `float32` | 1 decimal (`1.0 .. 360.0`) | No | Minutes, `> 0` | Door-to-provider wait (coupled to `bed_occupancy_pct` & `ESI`) |
| `heart_rate_bpm` | `int16` | `38 .. 195` | **Yes (~1%)** | Beats/min | Coupled to `ESI`; ~1% intentional `NULL` sensor drops |
| `systolic_bp_mmhg` | `int16` | `65 .. 225` | No | mmHg | Systolic blood pressure coupled to severity |
| `spo2_pct` | `float32` | 1 decimal (`70.0 .. 100.0`) | No | `%` | Oxygen saturation coupled to severity |
| `temp_c` | `float32` | 1 decimal (`34.5 .. 41.5`) | No | `°C` | Body temperature |
| `disposition` | `string` (UTF-8) | Localized | No | CDC-calibrated | Outcome: Discharged, Ward, ICU, Transferred, LWBS |

---

## Table 5: `lab_med_events.parquet` *(Sample: 20,000 rows | Full: 3,000,000 rows)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `clinical_event_id` | `int64` | `1 .. N` | No | **PK** | Unique lab or medication administration event ID |
| `encounter_id` | `int64` | Integer | No | **FK** → `er_encounters.encounter_id` | Parent ER visit |
| `event_offset_min` | `int16` | `5 .. 239` | No | Minutes after arrival | Relative clinical event offset |
| `event_type` | `string` (UTF-8) | Localized | No | Scenario-coupled | WBC Blood Count, Troponin Cardiac Assay, IV Antibiotic, Analgesic |
| `numeric_value` | `float32` | 2 decimals | No | Physiological range | WBC (`4.2–32.0`), Troponin (`2.0–850.0`), Med doses (`325–2000`) |
| `unit` | `string` (UTF-8) | SI / clinical | No | `10^9/L`, `ng/L`, `mg` | Explicit clinical measurement or dosage unit |
| `is_critical_flag` | `uint8` | `0` or `1` | No | Labs only (`0` for meds) | `1` = Critical lab result (`0` lab events generated for `LWBS` encounters) |

---

## Table 6: `claims_billing.parquet` *(Sample: 45,000 rows | Full: 9,000,000 rows)*

| Column | Arrow / Parquet Type | Precision / Format | Nullable | Key / Constraint | Description |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `claim_line_id` | `int64` | `1 .. N` | No | **PK** | Unique billing claim line-item ID |
| `encounter_id` | `int64` | Integer | No | **FK** → `er_encounters.encounter_id` | Parent ER encounter |
| `patient_id` | `int32` | Integer | No | **FK** (Exact match) | Matches `er_encounters.patient_id` |
| `hospital_id` | `int32` | Integer | No | **FK** (Exact match) | Matches `er_encounters.hospital_id` |
| `diagnosis_code_synth` | `string` (UTF-8) | `SYN-ICD10-*` | No | Exact match | Matches `er_encounters.diagnosis_code_synth` |
| `service_category` | `string` (UTF-8) | Localized | No | Disposition-coupled | Triage, Lab, CT, ICU Care, Pharmacy, Procedure |
| `procedure_code_synth` | `string` (UTF-8) | `SYN-CPT-*` | No | Category-aligned | `99283` Triage, `80053` Lab, `70450` CT, `99291` ICU, `96365` Pharm, `12001` Proc |
| `service_ts_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | `= arrival_ts_utc` | Date/time of clinical service |
| `submitted_ts_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | `+1..7 days` | Claim submission timestamp |
| `adjudicated_ts_utc` | `timestamp[ms, tz=UTC]` | ISO-8601 UTC | No | `+5..30 days` | Claim adjudication/settlement timestamp (enables Days in A/R) |
| `billed_amount_usd` | `float64` | 2 decimals (`USD`) | No | `> 0` | Gross billed charge (noisy multipliers on both clean and anomalous claims) |
| `allowed_amount_usd` | `float64` | 2 decimals (`USD`) | No | `0.00` on all `Denied -*` | Approved/allowed amount (`<= billed_amount_usd`; `0.00` strictly on all Denied claims) |
| `claim_status` | `string` (UTF-8) | Localized | No | Zero target leakage | Paid, Denied - Coding Error, Denied - Duplicate, Pending Review |
| `is_injected_anomaly` | `uint8` | `0` or `1` | No | Ground-truth label | `1` (~6.4%: `6.36%` in sample / `6.34%` in full) marks phantom ICU/CT/Proc and duplicate service/triage anomalies hidden across Paid (`70%`), Pending (`20%`), and Denied (`10%`) |

---

## Cross-Table Clinical & Billing Integration Rules

1. **Triage → Lab/Med Coupling:** High-acuity visits (`ESI 1–2`) predominantly receive **Troponin Cardiac Assays** & **WBC Blood Count** panels with elevated `is_critical_flag` rates (`35%` vs `4%`); `ESI 5` visits predominantly receive **Analgesics** / routine checks.
2. **Disposition → Billing Integrity:**
   * Non-anomalous **`LWBS`** (*Left Without Being Seen*) encounters only bill **ER Triage Assessment**.
   * Non-anomalous **ICU Daily Care** lines only occur on **`Admitted to ICU`** encounters.
3. **Zero Target Leakage:** `is_injected_anomaly == 1` claims are injected across **Paid (`70%`)**, **Pending Review (`20%`)**, and **Denied - Duplicate (`10%`)** statuses with noisy decimal multipliers so ML models must detect the cross-table clinical-billing contradiction rather than cheating on `claim_status` or `allowed_amount_usd == 0`. All `Denied -*` claims strictly carry `allowed_amount_usd = 0.00`.

---

## Author & Contact

* **Author / Creator:** Mohammad Taisir
* **Email:** `oracleapix@gmail.com`
* **WhatsApp / Phone:** `00962777437216`
