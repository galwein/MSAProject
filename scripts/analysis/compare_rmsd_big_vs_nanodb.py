#!/usr/bin/env python3
"""
Compare CDR RMSDs between Big DB and NanoDB runs.

Usage:
  python compare_rmsd_big_vs_nanodb.py \
      /path/to/antibodies_only_jobs_rmsd.csv \
      /path/to/antibodies_only_jobs_nanodb_rmsd.csv \
      [--output /path/to/diffs.csv]

This script:
  - Joins the two CSVs by pdb_id
  - Computes (nanoDB - BigDB) for:
        fit_rmsd,
        cdr1_ca_rmsd, cdr2_ca_rmsd, cdr3_ca_rmsd
  - Prints summary stats (mean, std, min, max, % within thresholds)
  - Optionally writes a per-job diff CSV
"""

import argparse
import csv
import math
import statistics
from pathlib import Path
from typing import Dict, List, Tuple


METRICS = ["fit_rmsd", "cdr1_ca_rmsd", "cdr2_ca_rmsd", "cdr3_ca_rmsd"]


def read_rmsd_csv(path: Path) -> Dict[str, Dict[str, float]]:
    """Read RMSD CSV into dict keyed by pdb_id."""
    data: Dict[str, Dict[str, float]] = {}
    with path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pdb_id = row.get("pdb_id")
            status = row.get("status", "")
            if not pdb_id or status and status != "success":
                continue
            entry: Dict[str, float] = {}
            for m in METRICS:
                val_str = row.get(m, "")
                try:
                    entry[m] = float(val_str) if val_str not in ("", "nan", "NaN") else math.nan
                except ValueError:
                    entry[m] = math.nan
            data[pdb_id] = entry
    return data


def summarize_diffs(
    big: Dict[str, Dict[str, float]],
    nano: Dict[str, Dict[str, float]],
) -> Tuple[Dict[str, List[float]], List[str]]:
    """Compute nano - big diffs per metric for common pdb_ids."""
    common_ids = sorted(set(big.keys()) & set(nano.keys()))
    diffs: Dict[str, List[float]] = {m: [] for m in METRICS}

    for pdb_id in common_ids:
        for m in METRICS:
            b = big[pdb_id].get(m, math.nan)
            n = nano[pdb_id].get(m, math.nan)
            if math.isnan(b) or math.isnan(n):
                continue
            diffs[m].append(n - b)

    return diffs, common_ids


def print_summary(diffs: Dict[str, List[float]], n_jobs: int) -> None:
    print("=" * 70)
    print("NanoDB vs Big DB RMSD comparison (nano - big)")
    print(f"Number of jobs with data: {n_jobs}")
    print("=" * 70)

    thresholds = [0.2, 0.5]

    for m in METRICS:
        values = diffs.get(m, [])
        if not values:
            print(f"\n=== {m}: no data ===")
            continue

        mean = statistics.mean(values)
        std = statistics.stdev(values) if len(values) > 1 else 0.0
        vmin, vmax = min(values), max(values)

        print(f"\n=== {m} (nano - big) ===")
        print(f"mean: {mean:.3f}, std: {std:.3f}, min: {vmin:.3f}, max: {vmax:.3f}")

        for thr in thresholds:
            frac_within = sum(1 for d in values if abs(d) < thr) / len(values) * 100.0
            print(f"  |Δ| < {thr:.1f} Å: {frac_within:5.1f}% of jobs")

        better = sum(1 for d in values if d < -0.2) / len(values) * 100.0
        worse = sum(1 for d in values if d > 0.2) / len(values) * 100.0
        print(f"  nano better by >0.2 Å: {better:5.1f}%   |   worse by >0.2 Å: {worse:5.1f}%")

    print("\nInterpretation:")
    print("  - Δ close to 0 and symmetric around 0 ⇒ nanoDB does not systematically hurt.")
    print("  - Focus especially on CDR3 CA RMSD and fit_rmsd.")


def write_diff_csv(
    out_path: Path,
    big: Dict[str, Dict[str, float]],
    nano: Dict[str, Dict[str, float]],
) -> None:
    common_ids = sorted(set(big.keys()) & set(nano.keys()))
    fieldnames = ["pdb_id"]
    for m in METRICS:
        fieldnames.extend([f"{m}_big", f"{m}_nano", f"{m}_diff"])

    with out_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for pdb_id in common_ids:
            row = {"pdb_id": pdb_id}
            for m in METRICS:
                b = big[pdb_id].get(m, math.nan)
                n = nano[pdb_id].get(m, math.nan)
                d = n - b if (not math.isnan(b) and not math.isnan(n)) else math.nan
                row[f"{m}_big"] = b
                row[f"{m}_nano"] = n
                row[f"{m}_diff"] = d
            writer.writerow(row)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Compare CDR RMSDs between Big DB and NanoDB runs (nano - big)."
    )
    ap.add_argument("big_csv", help="CSV from Big DB run (e.g., antibodies_only_jobs_rmsd.csv)")
    ap.add_argument("nano_csv", help="CSV from NanoDB run (e.g., antibodies_only_jobs_nanodb_rmsd.csv)")
    ap.add_argument(
        "-o",
        "--output",
        help="Optional output CSV for per-job diffs",
    )
    args = ap.parse_args()

    big_path = Path(args.big_csv)
    nano_path = Path(args.nano_csv)

    if not big_path.is_file():
        print(f"ERROR: Big DB CSV not found: {big_path}")
        return 1
    if not nano_path.is_file():
        print(f"ERROR: NanoDB CSV not found: {nano_path}")
        return 1

    big = read_rmsd_csv(big_path)
    nano = read_rmsd_csv(nano_path)

    diffs, common_ids = summarize_diffs(big, nano)
    print_summary(diffs, len(common_ids))

    if args.output:
        out_path = Path(args.output)
        write_diff_csv(out_path, big, nano)
        print(f"\nPer-job diffs written to: {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

