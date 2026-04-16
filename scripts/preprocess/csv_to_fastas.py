#!/usr/bin/env python3
"""
csv_to_fastas.py

Convert benchAbsGray Nb_Bound_meta.csv / Nb_Unbound_meta.csv into a directory
of single-sequence VH FASTA files, one per row.

Each CSV has columns: (index), PDB, Heavy Chain [, Antigen].
Output filenames match the PDB column with .pdb replaced by .fasta,
e.g. "8oud_0.pdb" → "8oud_0.fasta".

Usage
-----
python3 scripts/preprocess/csv_to_fastas.py \
    --csvs data/benchAbsGray/Nb_Bound_meta.csv data/benchAbsGray/Nb_Unbound_meta.csv \
    --output-dir data/benchAbsGray/fastas/
"""

import argparse
import csv
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert benchAbsGray meta CSVs to per-entry VH FASTA files."
    )
    parser.add_argument(
        "--csvs", nargs="+", required=True,
        help="One or more CSV files with 'PDB' and 'Heavy Chain' columns.",
    )
    parser.add_argument(
        "--output-dir", required=True,
        help="Directory to write FASTA files.",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    written = 0
    skipped = 0
    seen = set()

    for csv_path_str in args.csvs:
        csv_path = Path(csv_path_str)
        if not csv_path.exists():
            print(f"ERROR: CSV not found: {csv_path}", file=sys.stderr)
            return 1

        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pdb_name = row["PDB"].strip()         # e.g. "8oud_0.pdb"
                vh_seq = row["Heavy Chain"].strip()

                if not pdb_name or not vh_seq:
                    print(f"  WARNING: empty PDB or sequence in {csv_path.name}, skipping.", file=sys.stderr)
                    skipped += 1
                    continue

                # Deduplicate: same PDB entry may appear in both bound and unbound
                if pdb_name in seen:
                    continue
                seen.add(pdb_name)

                stem = pdb_name.replace(".pdb", "")   # e.g. "8oud_0"
                fasta_path = output_dir / f"{stem}.fasta"
                with open(fasta_path, "w", encoding="utf-8") as out:
                    out.write(f">{stem}\n{vh_seq}\n")
                written += 1

    print(f"Wrote {written} FASTA files to {output_dir}/ ({skipped} skipped)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
