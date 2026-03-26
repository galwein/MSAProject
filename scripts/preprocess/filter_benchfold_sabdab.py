#!/usr/bin/env python3
"""
filter_benchfold_sabdab.py

Cross-reference BenchFold nanobody CSV with SAbDab-nano summary TSV to produce
a filtered summary TSV suitable as input to sabdab_downloader.py.

Usage
-----
python3 scripts/preprocess/filter_benchfold_sabdab.py \
    --benchfold-csv  data/interface_nanobodies_only.csv \
    --sabdab-tsv     scripts/download_assemblies/sabdab_nano_summary_all.tsv \
    --output-tsv     data/benchfold_sabdab_filtered.tsv

Output
------
- A tab-separated file in the same format as the SAbDab summary TSV,
  containing only rows whose PDB code appears in the BenchFold CSV.
- An additional column 'antigen_chain_benchfold' is appended with the
  antigen chain letter(s) from BenchFold (needed for AF3 job generation).
"""

import argparse
import csv
import sys
from pathlib import Path


def load_benchfold_pdb_ids(csv_path: Path) -> dict:
    """
    Return {pdb_code_lower: antigen_chain} from BenchFold CSV.
    PDB IDs like '7xld-assembly1' are stripped to '7xld'.
    If a PDB appears with multiple antigen chains, the first is kept.
    """
    pdb_map: dict = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pdb_code = row["pdb_id"].split("-")[0].lower()
            if pdb_code not in pdb_map:
                pdb_map[pdb_code] = row.get("antigen_chain", "")
    return pdb_map


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Filter SAbDab-nano summary TSV to only BenchFold nanobodies.",
    )
    parser.add_argument("--benchfold-csv", required=True, help="BenchFold interface_nanobodies_only.csv")
    parser.add_argument("--sabdab-tsv", required=True, help="SAbDab-nano summary TSV (all nanobodies)")
    parser.add_argument("--output-tsv", required=True, help="Output filtered TSV")
    args = parser.parse_args()

    benchfold_csv = Path(args.benchfold_csv)
    sabdab_tsv = Path(args.sabdab_tsv)
    output_tsv = Path(args.output_tsv)

    if not benchfold_csv.exists():
        print(f"ERROR: BenchFold CSV not found: {benchfold_csv}", file=sys.stderr)
        return 1
    if not sabdab_tsv.exists():
        print(f"ERROR: SAbDab TSV not found: {sabdab_tsv}", file=sys.stderr)
        return 1

    # Load BenchFold PDB IDs
    pdb_map = load_benchfold_pdb_ids(benchfold_csv)
    print(f"BenchFold: {len(pdb_map)} unique PDB codes", file=sys.stderr)

    # Read SAbDab summary and filter
    output_tsv.parent.mkdir(parents=True, exist_ok=True)
    matched = 0
    missing = set(pdb_map.keys())

    with open(sabdab_tsv, encoding="utf-8") as fin, \
         open(output_tsv, "w", encoding="utf-8") as fout:
        header_line = fin.readline()
        # Write header + extra column
        fout.write(header_line.rstrip("\n") + "\tantigen_chain_benchfold\n")

        for line in fin:
            if not line.strip():
                continue
            pdb_code = line.split("\t")[0].strip().lower()
            if pdb_code in pdb_map:
                antigen_chain = pdb_map[pdb_code]
                fout.write(line.rstrip("\n") + "\t" + antigen_chain + "\n")
                matched += 1
                missing.discard(pdb_code)

    print(f"Matched: {matched} rows ({matched} SAbDab entries for BenchFold PDBs)", file=sys.stderr)
    if missing:
        print(f"WARNING: {len(missing)} BenchFold PDBs not found in SAbDab-nano:", file=sys.stderr)
        for pdb in sorted(missing):
            print(f"  {pdb}", file=sys.stderr)

    print(f"Output: {output_tsv}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
