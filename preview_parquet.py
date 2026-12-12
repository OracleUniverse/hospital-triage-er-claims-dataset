"""
Quick Parquet Preview & 1,000-Row CSV Preview Exporter.

Usage:
  python preview_parquet.py --dir output_sample
  python preview_parquet.py --dir output_sample --export-csv
"""

import argparse
from pathlib import Path
import pyarrow.parquet as pq


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="Directory containing .parquet files")
    parser.add_argument("--rows", type=int, default=5, help="Rows to print per table")
    parser.add_argument("--export-csv", action="store_true", help="Export 1,000-row CSV preview files")
    args = parser.parse_args()

    data_dir = Path(args.dir)
    csv_dir = data_dir / "csv_preview_1000"
    if args.export_csv:
        csv_dir.mkdir(exist_ok=True)

    for p in sorted(data_dir.glob("*.parquet")):
        pf = pq.ParquetFile(p)
        print(f"\n=== {p.name} ({pf.metadata.num_rows:,} rows, {p.stat().st_size / 1024:.1f} KB) ===")
        first_batch = next(pf.iter_batches(batch_size=max(args.rows, 1000)))
        df_head = first_batch.slice(0, args.rows).to_pandas()
        print(df_head.to_string(index=False))

        if args.export_csv:
            df_1k = first_batch.slice(0, 1000).to_pandas()
            if "heart_rate_bpm" in df_1k.columns:
                df_1k["heart_rate_bpm"] = df_1k["heart_rate_bpm"].astype("Int64")
            csv_path = csv_dir / p.name.replace(".parquet", "_preview.csv")
            try:
                df_1k.to_csv(csv_path, index=False, encoding="utf-8-sig")
            except PermissionError:
                print(f"  [Skipped CSV export for {csv_path.name} — file is open in Excel]")

    if args.export_csv:
        print(f"\nExported 1,000-row CSV previews (Excel UTF-8 ready) -> {csv_dir}")


if __name__ == "__main__":
    main()
