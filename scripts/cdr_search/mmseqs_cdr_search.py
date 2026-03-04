#!/usr/bin/env python3
"""
MMseqs2-based CDR sequence search for antibody data.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple

import pandas as pd


def check_mmseqs2() -> bool:
    """Check if MMseqs2 is installed and available."""
    try:
        subprocess.run(["mmseqs", "version"], capture_output=True, text=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def _is_metadata_json_line(first_line: str) -> bool:
    """
    Detect AIRR-style metadata first line.

    Handles:
    - {"Run": ...}
    - "{""Run"": ...}"  (quoted JSON cell)
    """
    s = first_line.lstrip("\ufeff").strip()
    return s.startswith("{") or s.startswith("\"{")


class CsvDictReader:
    """Open CSV with metadata-header handling and large-field support."""

    def __init__(self, path: str):
        self.path = path
        self._f = None
        self.reader = None

    def __enter__(self):
        import csv as csv_module

        csv_module.field_size_limit(sys.maxsize)
        self._f = open(self.path, "r", encoding="utf-8")
        first_line = self._f.readline()
        if not _is_metadata_json_line(first_line):
            self._f.seek(0)
        self.reader = csv_module.DictReader(self._f)
        return self.reader

    def __exit__(self, exc_type, exc, tb):
        if self._f:
            self._f.close()
        return False


def extract_cdr_sequences(csv_files: List[str], cdr_type: str = "all") -> Tuple[pd.DataFrame, Dict[str, Dict[str, object]]]:
    """Extract CDR sequences from CSV files."""
    all_rows = []
    seq_id_to_row: Dict[str, Dict[str, object]] = {}
    seq_counter = 0

    for csv_file in csv_files:
        print(f"Reading {csv_file}...", file=sys.stderr)
        try:
            with CsvDictReader(csv_file) as reader:
                fieldnames = reader.fieldnames or []
                cdr1_col = None
                cdr2_col = None
                cdr3_col = None

                for col in fieldnames:
                    col_lower = col.lower()
                    if "cdr1" in col_lower and ("aa" in col_lower or "amino" in col_lower):
                        cdr1_col = col
                    elif "cdr2" in col_lower and ("aa" in col_lower or "amino" in col_lower):
                        cdr2_col = col
                    elif "cdr3" in col_lower and ("aa" in col_lower or "amino" in col_lower):
                        cdr3_col = col

                if not cdr3_col:
                    print(f"Warning: Could not find CDR columns in {csv_file}", file=sys.stderr)
                    print(f"  Available columns: {fieldnames[:10]}...", file=sys.stderr)
                    continue

                for row_idx, row in enumerate(reader):
                    cdr1_seq = str(row.get(cdr1_col, "")) if cdr1_col and row.get(cdr1_col) else ""
                    cdr2_seq = str(row.get(cdr2_col, "")) if cdr2_col and row.get(cdr2_col) else ""
                    cdr3_seq = str(row.get(cdr3_col, "")) if cdr3_col and row.get(cdr3_col) else ""

                    if not cdr3_seq or cdr3_seq.lower() == "nan":
                        continue

                    if cdr_type == "all":
                        combined_seq = f"{cdr1_seq}|{cdr2_seq}|{cdr3_seq}"
                    elif cdr_type == "cdr1":
                        combined_seq = cdr1_seq
                    elif cdr_type == "cdr2":
                        combined_seq = cdr2_seq
                    else:
                        combined_seq = cdr3_seq

                    seq_id = f"seq_{seq_counter}"
                    seq_counter += 1
                    seq_id_to_row[seq_id] = {
                        "file": csv_file,
                        "row_index": row_idx,
                        "cdr1": cdr1_seq,
                        "cdr2": cdr2_seq,
                        "cdr3": cdr3_seq,
                    }
                    all_rows.append(
                        {
                            "seq_id": seq_id,
                            "sequence": combined_seq,
                            "cdr1": cdr1_seq,
                            "cdr2": cdr2_seq,
                            "cdr3": cdr3_seq,
                            "source_file": csv_file,
                            "row_index": row_idx,
                        }
                    )
        except Exception as e:
            print(f"Warning: Error reading {csv_file}: {e}", file=sys.stderr)
            continue

    return pd.DataFrame(all_rows), seq_id_to_row


def create_fasta_from_dataframe(df: pd.DataFrame, output_file: str) -> None:
    """Create a FASTA file from DataFrame with sequences."""
    with open(output_file, "w", encoding="utf-8") as f:
        for _, row in df.iterrows():
            seq_id = row["seq_id"]
            sequence = str(row["sequence"]).replace("|", "")
            f.write(f">{seq_id}\n{sequence}\n")


def create_mmseqs_db(csv_files: List[str], output_db: str, cdr_type: str = "cdr3", temp_dir: Optional[str] = None) -> str:
    """Create an MMseqs2 database from CDR sequences in CSV files."""
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="mmseqs_cdr_")
    else:
        os.makedirs(temp_dir, exist_ok=True)

    print("Extracting CDR sequences...", file=sys.stderr)
    df, seq_id_to_row = extract_cdr_sequences(csv_files, cdr_type=cdr_type)
    if len(df) == 0:
        raise ValueError("No CDR sequences found in input files")

    print(f"Found {len(df)} sequences", file=sys.stderr)
    fasta_file = os.path.join(temp_dir, "sequences.fasta")
    create_fasta_from_dataframe(df, fasta_file)

    mapping_file = os.path.join(temp_dir, "seq_id_mapping.json")
    with open(mapping_file, "w", encoding="utf-8") as f:
        json.dump(seq_id_to_row, f, indent=2)

    print(f"Creating MMseqs2 database: {output_db}...", file=sys.stderr)
    subprocess.run(["mmseqs", "createdb", fasta_file, output_db], capture_output=True, text=True, check=True)
    print(f"Database created successfully: {output_db}", file=sys.stderr)
    print(f"Mapping file saved to: {mapping_file}", file=sys.stderr)
    return mapping_file


def search_mmseqs_db(
    query_sequences: Dict[str, str],
    db_name: str,
    output_file: str,
    mapping_file: str,
    sensitivity: float = 7.5,
    coverage: float = 0.8,
    identity: float = 0.0,
    temp_dir: Optional[str] = None,
):
    """Search query CDR sequences against MMseqs2 database."""
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="mmseqs_search_")
    else:
        os.makedirs(temp_dir, exist_ok=True)

    with open(mapping_file, "r", encoding="utf-8") as f:
        seq_id_to_row = json.load(f)

    query_fasta = os.path.join(temp_dir, "query.fasta")
    with open(query_fasta, "w", encoding="utf-8") as f:
        for query_id, sequence in query_sequences.items():
            f.write(f">{query_id}\n{sequence}\n")

    query_db = os.path.join(temp_dir, "query_db")
    subprocess.run(["mmseqs", "createdb", query_fasta, query_db], capture_output=True, check=True)

    result_db = os.path.join(temp_dir, "result_db")
    print(f"Searching database (sensitivity={sensitivity})...", file=sys.stderr)
    cmd = [
        "mmseqs",
        "search",
        query_db,
        db_name,
        result_db,
        temp_dir,
        "-s",
        str(sensitivity),
        "--min-seq-id",
        str(identity),
        "--cov-mode",
        "1",  # query coverage
        "-c",
        str(coverage),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print("ERROR: mmseqs search failed.", file=sys.stderr)
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        raise subprocess.CalledProcessError(proc.returncode, cmd)

    result_tsv = os.path.join(temp_dir, "result.tsv")
    subprocess.run(
        ["mmseqs", "convertalis", query_db, db_name, result_db, result_tsv],
        capture_output=True,
        check=True,
    )

    print("Mapping results to full entries...", file=sys.stderr)
    results = []

    with open(result_tsv, "r", encoding="utf-8") as f:
        for line in f:
            fields = line.strip().split("\t")
            if len(fields) < 3:
                continue
            query_id = fields[0]
            target_id = fields[1]
            identity_val = float(fields[2])
            coverage_val = float(fields[3]) if len(fields) > 3 else 0.0

            if target_id not in seq_id_to_row:
                continue
            mapping = seq_id_to_row[target_id]
            csv_file = str(mapping["file"])
            row_idx = int(mapping["row_index"])

            with CsvDictReader(csv_file) as reader:
                rows = list(reader)
                if row_idx >= len(rows):
                    continue
                full_row = rows[row_idx].copy()
                full_row["query_id"] = query_id
                full_row["match_identity"] = identity_val
                full_row["match_coverage"] = coverage_val
                full_row["matched_cdr1"] = mapping.get("cdr1", "")
                full_row["matched_cdr2"] = mapping.get("cdr2", "")
                full_row["matched_cdr3"] = mapping.get("cdr3", "")
                results.append(full_row)

    if results:
        pd.DataFrame(results).to_csv(output_file, index=False)
        print(f"Found {len(results)} matches. Results saved to: {output_file}", file=sys.stderr)
    else:
        print("No matches found.", file=sys.stderr)

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="MMseqs2 CDR sequence search")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    create_parser = subparsers.add_parser("create-db", help="Create MMseqs2 database from CSV files")
    create_parser.add_argument("csv_files", nargs="+", help="Input CSV files")
    create_parser.add_argument("--output-db", required=True, help="Output database name")
    create_parser.add_argument("--cdr-type", choices=["all", "cdr1", "cdr2", "cdr3"], default="cdr3", help="Which CDR to index")
    create_parser.add_argument("--temp-dir", help="Temporary directory")

    search_parser = subparsers.add_parser("search", help="Search CDR sequences")
    search_parser.add_argument("--db", required=True, help="MMseqs2 database name")
    search_parser.add_argument("--mapping", required=True, help="Sequence ID mapping JSON file")
    search_parser.add_argument("--output", required=True, help="Output CSV file")
    search_parser.add_argument("--cdr1", help="CDR1 sequence to search")
    search_parser.add_argument("--cdr2", help="CDR2 sequence to search")
    search_parser.add_argument("--cdr3", help="CDR3 sequence to search")
    search_parser.add_argument("--sensitivity", type=float, default=7.5, help="MMseqs2 sensitivity (1-7.5)")
    search_parser.add_argument("--coverage", type=float, default=0.8, help="Minimum coverage threshold")
    search_parser.add_argument("--identity", type=float, default=0.0, help="Minimum identity threshold")
    search_parser.add_argument("--temp-dir", help="Temporary directory")

    args = parser.parse_args()

    if not check_mmseqs2():
        print("ERROR: MMseqs2 not found (or not runnable on this CPU).", file=sys.stderr)
        print("Try: `which mmseqs` and `mmseqs version` in the same shell.", file=sys.stderr)
        return 1

    if args.command == "create-db":
        mapping_file = create_mmseqs_db(args.csv_files, args.output_db, cdr_type=args.cdr_type, temp_dir=args.temp_dir)
        print(f"\nDatabase created: {args.output_db}")
        print(f"Mapping file: {mapping_file}")
        print("\nTo search, use:")
        print(f"  python3 {sys.argv[0]} search --db {args.output_db} --mapping {mapping_file} --cdr3 <sequence> --output results.csv")
        return 0

    if args.command == "search":
        query_sequences = {}
        if args.cdr3:
            query_sequences["query_cdr3"] = args.cdr3
        if args.cdr1:
            query_sequences["query_cdr1"] = args.cdr1
        if args.cdr2:
            query_sequences["query_cdr2"] = args.cdr2

        if not query_sequences:
            print("ERROR: At least one CDR sequence must be provided (--cdr1, --cdr2, or --cdr3)", file=sys.stderr)
            return 1

        search_mmseqs_db(
            query_sequences,
            args.db,
            args.output,
            args.mapping,
            sensitivity=args.sensitivity,
            coverage=args.coverage,
            identity=args.identity,
            temp_dir=args.temp_dir,
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
