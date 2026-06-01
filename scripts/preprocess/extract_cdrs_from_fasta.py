#!/usr/bin/env python3
"""
extract_cdrs_from_fasta.py

Primary job: **extract CDR1/CDR2/CDR3 (IMGT scheme)** from a VH sequence
using AbNumber, and write a manifest TSV that the MSA pipeline consumes.

Secondary job: for multi-chain FASTAs, also **pick the VH chain** by
reference to a chain mapping (--chain-csv), so downstream stages don't
have to know which chain letter is the heavy chain.

Inputs / outputs
----------------
- --fastas-dir : directory of FASTA files (one or more records per file)
- --output-tsv : the real output. One row per input file:
                 pdb_id  cdr1  cdr2  cdr3  vh_fasta  has_light_chain
- --output-dir : per-input VH FASTA written here (single-record, single-line).
                 The path of this file goes into the TSV's `vh_fasta` column
                 and is opened by the downstream MSA pipeline as the query
                 record — so this dir is REQUIRED (not just for inspection).
                 - Single-record input → essentially a normalised copy.
                 - Multi-chain input   → only the heavy chain is kept.
- --chain-csv  : (optional, legacy) maps pdb_id → heavy-chain letter for
                 multi-chain FASTAs from pdb2fasta. Skip for single-record
                 inputs (default chain letter 'H' is used if needed).

Usage
-----
# Single-record VH FASTAs (typical):
python3 scripts/preprocess/extract_cdrs_from_fasta.py \
    --fastas-dir  data/benchfold/sabdab_dataset_fastas/ \
    --output-dir  data/benchfold/vh_fastas/ \
    --output-tsv  data/benchfold/cdrs.tsv

# Multi-chain FASTAs (need --chain-csv to pick VH):
python3 scripts/preprocess/extract_cdrs_from_fasta.py \
    --fastas-dir  data/benchfold/fastas_sabdab/ \
    --output-dir  data/benchfold/vh_fastas/ \
    --output-tsv  data/benchfold/cdrs.tsv \
    --chain-csv   data/benchfold/interface_nanobodies_sabdab.csv

Output
------
- <output-dir>/<pdb_id>.fasta   VH-only FASTA, one per entry
- <output-tsv>                  Tab-separated manifest:
    pdb_id  cdr1  cdr2  cdr3  vh_fasta  has_light_chain

Notes
-----
- Requires: pip install abnumber
- Entries where AbNumber cannot assign IMGT numbering (non-Ig sequences,
  truncated chains) are written with empty CDR fields and flagged in stderr.
- The VH FASTA header is preserved from the source file; the sequence
  is written as a single line (no wrapping).
"""

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def parse_fasta(path: Path) -> Dict[str, str]:
    """Return {header: sequence} for all records in a FASTA file."""
    records: Dict[str, str] = {}
    current_header: Optional[str] = None
    current_parts: List[str] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            if not line:
                continue
            if line.startswith(">"):
                if current_header is not None:
                    records[current_header] = "".join(current_parts)
                current_header = line[1:].strip()
                current_parts = []
            else:
                current_parts.append(line)
    if current_header is not None:
        records[current_header] = "".join(current_parts)
    return records


def find_chain(records: Dict[str, str], chain_letter: str) -> Optional[Tuple[str, str]]:
    """Return (header, sequence) for the first record whose header ends with :<chain_letter>."""
    for header, seq in records.items():
        # SAbDab headers: "{pdbid}:{chain}\t{length}" or "{pdbid}:{chain}"
        chain_part = header.split("\t")[0]  # strip tab + length if present
        if chain_part.endswith(f":{chain_letter}"):
            return header, seq
    return None


def extract_cdrs(seq: str) -> Tuple[str, str, str]:
    """
    Run AbNumber on seq with IMGT scheme.
    Returns (cdr1, cdr2, cdr3) or raises ChainParseError if numbering fails.
    """
    from abnumber import Chain  # type: ignore[import]
    chain = Chain(seq, scheme="imgt")
    return chain.cdr1_seq, chain.cdr2_seq, chain.cdr3_seq


def process_fasta(
    fasta_path: Path,
    output_dir: Path,
    ab_chain: Optional[str] = None,
    has_light: Optional[bool] = None,
) -> dict:
    """
    Process one FASTA file. Returns a dict with keys:
        pdb_id, cdr1, cdr2, cdr3, vh_fasta, has_light_chain, error

    Handles two cases:
    1. Single-record VH FASTAs from sabdab_downloader.py — reads the only record.
    2. Multi-chain FASTAs — uses ab_chain (or defaults to 'H') to pick the chain.

    If has_light is provided, use it instead of looking for ':L'.
    """
    pdb_id = fasta_path.stem  # e.g. "7ox1_0" or "7XLD" or "7xld_N_VH"
    records = parse_fasta(fasta_path)

    result = {
        "pdb_id": pdb_id,
        "cdr1": "",
        "cdr2": "",
        "cdr3": "",
        "vh_fasta": "",
        "has_light_chain": False,
        "error": "",
    }

    # Detect light chain presence
    if has_light is not None:
        result["has_light_chain"] = has_light
    else:
        result["has_light_chain"] = find_chain(records, "L") is not None

    # Find the VH sequence
    if len(records) == 1 and ab_chain is None:
        # Single-record VH FASTA (from sabdab_downloader.py --sequences)
        h_header, h_seq = next(iter(records.items()))
    else:
        # Multi-chain FASTA — find the right chain
        chain_letter = ab_chain if ab_chain else "H"
        h_chain = find_chain(records, chain_letter)
        if h_chain is None:
            result["error"] = f"No chain '{chain_letter}' found"
            print(f"  WARNING [{fasta_path.name}]: no chain '{chain_letter}' in FASTA — skipping.", file=sys.stderr)
            return result
        h_header, h_seq = h_chain

    # Write H-chain only FASTA
    vh_fasta_path = output_dir / f"{pdb_id}.fasta"
    with open(vh_fasta_path, "w", encoding="utf-8") as f:
        f.write(f">{h_header}\n{h_seq}\n")
    result["vh_fasta"] = str(vh_fasta_path)

    # Run AbNumber
    try:
        cdr1, cdr2, cdr3 = extract_cdrs(h_seq)
        result["cdr1"] = cdr1
        result["cdr2"] = cdr2
        result["cdr3"] = cdr3
    except Exception as e:
        result["error"] = str(e)
        print(
            f"  WARNING [{fasta_path.name}]: AbNumber failed ({e}) — CDRs left empty.",
            file=sys.stderr,
        )

    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Extract VH sequences and CDR1/2/3 annotations from SAbDab VH FASTAs "
            "using AbNumber (IMGT scheme). Writes per-entry VH FASTAs and a manifest TSV."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--fastas-dir", required=True,
        help="Directory containing VH FASTA files (.fasta or .fa, one per structure).",
    )
    parser.add_argument(
        "--output-dir", required=True,
        help="Directory to write VH-only FASTAs.",
    )
    parser.add_argument(
        "--output-tsv", required=True,
        help="Path for the output manifest TSV.",
    )
    parser.add_argument(
        "--chain-csv", default=None,
        help="(Legacy) CSV with 'pdb_id' and 'sabdab_Hchain' columns. "
             "Only needed for multi-chain FASTAs from pdb2fasta. "
             "Not needed for SAbDab-downloaded VH FASTAs.",
    )
    args = parser.parse_args()

    fastas_dir = Path(args.fastas_dir)
    output_dir = Path(args.output_dir)
    output_tsv = Path(args.output_tsv)

    if not fastas_dir.exists():
        print(f"ERROR: --fastas-dir not found: {fastas_dir}", file=sys.stderr)
        return 1

    try:
        from abnumber import Chain  # noqa: F401 — verify import before processing
    except ImportError:
        print(
            "ERROR: abnumber is not installed. Run: pip install abnumber",
            file=sys.stderr,
        )
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)
    output_tsv.parent.mkdir(parents=True, exist_ok=True)

    fasta_files = sorted(
        p for p in fastas_dir.iterdir()
        if p.suffix in (".fasta", ".fa") and not p.name.startswith(".")
    )
    if not fasta_files:
        print(f"ERROR: no .fasta/.fa files found in {fastas_dir}", file=sys.stderr)
        return 1

    # Load chain mapping from CSV if provided
    chain_map: Dict[str, str] = {}  # pdb_code_upper → antibody chain letter in SAbDab PDB
    light_map: Dict[str, bool] = {}  # pdb_code_upper → has_light_chain
    if args.chain_csv:
        csv_path = Path(args.chain_csv)
        if not csv_path.exists():
            print(f"ERROR: --chain-csv not found: {csv_path}", file=sys.stderr)
            return 1
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pdb_code = row["pdb_id"].split("-")[0].upper()
                # Use sabdab_Hchain (original PDB chain letter) for SAbDab FASTAs,
                # not antibody_chain (FoldBench assembly chain letter which may differ).
                chain_map[pdb_code] = row["sabdab_Hchain"]
                lchain = row.get("sabdab_Lchain", "NA").strip()
                light_map[pdb_code] = lchain not in ("NA", "")
        print(f"Loaded chain mapping for {len(chain_map)} PDBs from {csv_path}", file=sys.stderr)

    print(f"Processing {len(fasta_files)} FASTAs from {fastas_dir} ...", file=sys.stderr)

    fieldnames = ["pdb_id", "cdr1", "cdr2", "cdr3", "vh_fasta", "has_light_chain"]
    rows = []
    n_ok = 0
    n_warn = 0

    for fasta_path in fasta_files:
        pdb_key = fasta_path.stem.upper()  # e.g. "7XLD"
        ab_chain = chain_map.get(pdb_key)
        has_light = light_map.get(pdb_key)
        result = process_fasta(fasta_path, output_dir, ab_chain=ab_chain, has_light=has_light)
        rows.append(result)
        if result["error"]:
            n_warn += 1
        else:
            n_ok += 1

    with open(output_tsv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
            delimiter="\t",
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"\nDone. {n_ok} entries OK, {n_warn} warnings.\n"
        f"Manifest : {output_tsv}\n"
        f"VH FASTAs: {output_dir}/",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
