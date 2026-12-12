# Synthetic Hospital Triage, Staffing, Clinical Events & Claims Dataset (6 Tables)

**100% Synthetic / Zero Real PII / HIPAA & GDPR Safe**

This dataset models an end-to-end hospital Emergency Department operational and revenue-cycle pipeline across **6 linked Parquet tables**—designed for:
* **Healthcare AI & Predictive Triage** (coupled vital signs, ESI severity, lab/medication events, ICU admission prediction)
* **Hospital Staffing & Patient Flow Optimization** (nurse/physician shift staffing linked directly to bed occupancy, ER wait times, and LWBS rates)
* **Claims Integrity, Fraud & Anomaly Detection** (billing lines with strict `allowed <= billed` invariants and labeled duplicate/upcoding anomalies)
* **ETL, Warehouse & Multi-Table Join Benchmarking** (ZSTD-compressed Parquet + exact `ground_truth.json` + SHA-256 verification)

---

## 1. Editions & Language Subfolders

Each language/locale edition is generated cleanly into its own subfolder (`output_<mode>/<locale>/`):

| Locale Flag | Subfolder | Target Market & Facility Locales |
| :--- | :--- | :--- |
| `--locale en` *(Default)* | `en/` | Pure English (`en_US`, `en_GB`, `en_AU`) — Global standard |
| `--locale de` | `de/` | German (`de_DE`, `de_AT`, `de_CH`) — DACH healthcare market |
| `--locale ar` | `ar/` | Arabic (`ar_JO`, `ar_SA`, `ar_AE`, `ar_QA`, `ar_KW`) — MENA / GCC healthcare |
| `--locale es` | `es/` | Spanish (`es_ES`, `es_MX`, `es_CO`, `es_CL`) — Spain & Latin America |
| `--locale multi` | `multi/` | Mixed UTF-8 Stress Edition (EN + DE + AR + ES combined) |

| Pack Size | Total Rows | Format | Availability |
| :--- | :--- | :--- | :--- |
| **Free 100K Sample (`sample`)** | **99,550 rows** | Parquet (ZSTD) + `ground_truth.json` + `csv_preview_1000/` | [Hugging Face](https://huggingface.co/datasets/MohammadTaisir/hospital-triage-er-claims-sample) / [Kaggle](https://www.kaggle.com/datasets/mtmnq2025/hospital-triage-er-flow-and-claims-twin-100k-sample) |
| **Full Commercial Pack (`full`)** | **18,274,000 rows** | Parquet (ZSTD) + `ground_truth.json` + `sha256sums.txt` | **Polar.sh ($49 / $99)** — links below |
| **Custom Schema Twin** | Custom (10M–100M+) | Parquet / CSV / SQL | Custom B2B Order |

### Full Commercial Pack — Instant Download (Polar.sh)
* **All-5 Languages Bundle (~91.3M total rows, $99):** https://buy.polar.sh/polar_cl_nDjg3bHBIn5ueqYljc9rUcvsPGOyQSr0CbVRu28Jqce
* **English (`en`, 18.27M rows, $49):** https://buy.polar.sh/polar_cl_HAMTLnRyIAQk2ALWHUfDTXZtsUUwOGTrm4rWB0V7DOZ
* **Arabic (`ar`, 18.27M rows, $49):** https://buy.polar.sh/polar_cl_efanYx9NS3So1lSh96vxPK6fGTsQrFD1XYTkz2ntWgJ
* **German (`de`, 18.27M rows, $49):** https://buy.polar.sh/polar_cl_jbxWMznmb9GRNeV0NBtGEdV7VzEFmq5vzMKP30zhHSb
* **Spanish (`es`, 18.27M rows, $49):** https://buy.polar.sh/polar_cl_plDdGGwdzQM9Rfq2WqOW2VyE7WSLkJeIqrBuL43GTxP
* **Multi UTF-8 (`multi`, 18.27M rows, $49):** https://buy.polar.sh/polar_cl_ALbbhxdvJChlvg0LKcON8NzIpTAL0avHc86bm0nS82U

---

## 2. Schema Overview (6 Linked Tables)

1. **`hospitals.parquet`** — Facility capacity, trauma level (`1..3`), region, and UTF-8 locale codes.
2. **`patients.parquet`** — Synthetic **adult (`18–92`, `birth_year 1933–2007`)** patient demographics (`home_hospital_id`, `birth_year`, `sex`, `blood_group`, age-scaled `chronic_score`, age-gated `insurance_tier`).
3. **`staff_shifts.parquet`** — 8-hour shift rosters (`nurses_on_duty`, `physicians_on_duty`, `bed_occupancy_pct` with seasonal waves).
4. **`er_encounters.parquet`** — Triage acuity (`ESI 1..5`), `wait_time_min` (coupled to occupancy & acuity), vitals (`heart_rate_bpm`, `systolic_bp_mmhg`, `spo2_pct`, `temp_c` with ~1% intentional `NULL` sensor drops), and `disposition`.
5. **`lab_med_events.parquet`** — Time-ordered clinical lab/medication events (*WBC Blood Count*, *Troponin Cardiac Assay*, *IV Antibiotic (Ceftriaxone)*, *Analgesic (Acetaminophen/IV)*) with explicit SI/clinical units (`10^9/L`, `ng/L`, `mg`) and `is_critical_flag` (`0` clinical events on LWBS visits).
6. **`claims_billing.parquet`** — Claim line-items using synthetic `SYN-CPT-*` codes, `billed_amount_usd`, `allowed_amount_usd` (`<= billed_amount_usd`), `claim_status`, and `is_injected_anomaly`.

---

## 3. Verification & Provenance Guarantee

* **Compact Schema Cardinality:** Designed as a focused, high-signal benchmark featuring **15 core ED diagnosis categories** (`SYN-ICD10-*`), **6 CPT service categories** (`SYN-CPT-*`), and **4 high-signal lab/medication event types** (`WBC Blood Count`, `Troponin Cardiac Assay`, `IV Antibiotic (Ceftriaxone)`, `Analgesic (Acetaminophen/IV)`).
* **Zero Real Patient Data:** Every record is algorithmically synthesized from scratch using deterministic seeded generation. No scraped, copyrighted, or real EHR records are used.
* **Real-World Statistical Calibration:** Triage acuity (`ESI 1–5`), inpatient/ICU admission shares, and LWBS rates are calibrated against publicly published aggregate US **CDC NCHS NHAMCS** Emergency Department survey distributions (Public Domain).
* **Zero Proprietary Code Tables:** Procedure codes use the synthetic `SYN-CPT-*` prefix.
* **Verified Ground Truth:** Every release ships with `ground_truth.json` and `sha256sums.txt` confirming `0` orphan foreign keys, exact aggregate sums, and strict invariant compliance.

---

## 4. Quick Usage (Python / PyArrow / DuckDB)

```python
import pyarrow.parquet as pq

encounters = pq.read_table("er_encounters.parquet")
claims = pq.read_table("claims_billing.parquet")
print("Encounters:", encounters.num_rows, "Claims:", claims.num_rows)
```

---

## 5. Reproduction & Verification Commands

```bash
# Generate 100K free sample in pure English (default -> output_sample/en/)
python generate_hospital_dataset.py --mode sample --locale en

# Generate other language editions in their own subfolders (de/, ar/, es/, multi/)
python generate_hospital_dataset.py --mode sample --locale ar
python generate_hospital_dataset.py --mode sample --locale de

# Generate Full 18.27M commercial pack (English default -> output_full/en/)
python generate_hospital_dataset.py --mode full --locale en

# Verify checksums, foreign keys, invariants & ground_truth.json
python verify_hospital_dataset.py --dir output_sample/en

# Preview Parquet tables & export 1,000-row Excel CSV previews
python preview_parquet.py --dir output_sample/en --rows 5 --export-csv
```

---

## 6. Author, Custom B2B Orders & Contact

* **Author / Creator:** Mohammad Taisir
* **Email:** `oracleapix@gmail.com`
* **WhatsApp / Phone:** `00962777437216`
