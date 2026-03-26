#!/usr/bin/env python3
"""
filter_single_chain_nanobodies.py

Filter an interface CSV to keep only single-chain nanobodies.

Multi-chain antibodies (e.g. Fab with H+L) have multiple antibody chains at the
interface; nanobodies have exactly one. This script filters by pdb_id: keep
only those structures where exactly one distinct antibody_chain participates.

Usage:
  python3 scripts/preprocess/filter_single_chain_nanobodies.py \\
      --input /path/to/interface_antibody_antigen.csv \\
      --output /path/to/nanobodies_only.csv
"""

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Filter interface CSV to single-chain nanobodies only.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--input", "-i", required=True, help="Input CSV path")
    parser.add_argument("--output", "-o", required=True, help="Output CSV path")
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Print counts to stderr",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"ERROR: input not found: {input_path}", file=sys.stderr)
        return 1

    # Count antibody chains per pdb_id
    by_pdb: defaultdict[str, set[str]] = defaultdict(set)
    rows: list[dict[str, str]] = []

    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        if not fieldnames:
            print("ERROR: empty CSV", file=sys.stderr)
            return 1
        for row in reader:
            rows.append(row)
            by_pdb[row["pdb_id"]].add(row["antibody_chain"])

    single_chain_pdbs = {p for p, chains in by_pdb.items() if len(chains) == 1}
    filtered = [r for r in rows if r["pdb_id"] in single_chain_pdbs]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(filtered)

    if args.stats:
        n_multi = len(by_pdb) - len(single_chain_pdbs)
        print(
            f"Single-chain pdb_ids: {len(single_chain_pdbs)}  "
            f"Multi-chain pdb_ids: {n_multi}  "
            f"Output rows: {len(filtered)}",
            file=sys.stderr,
        )

    print(f"Wrote {len(filtered)} rows to {output_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
