#!/usr/bin/env python3
"""
extract_vh_domain.py

Extract VH-domain-only sequences from raw PDB chain FASTAs using AbNumber (IMGT).
Strips signal peptides, His-tags, and any non-VH residues by keeping only
positions that AbNumber assigns to the VH domain.

Usage:
  python3 extract_vh_domain.py \
      --input-dir  data/benchAbsGray_pdb_seqs/vh_fastas_no_histag/ \
      --output-dir data/benchAbsGray_pdb_seqs/vh_fastas_vh_only/

Output:
  - <output-dir>/<pdb_id>.fasta   VH-only FASTA per entry
  - Prints summary of trimmed residues to stdout

Requires: pip install abnumber
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional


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


def extract_vh_sequence(seq: str) -> str:
    """
    Use AbNumber to identify VH domain residues and return only those.
    AbNumber's Chain object aligns the sequence to the IMGT numbering scheme
    and identifies which residues belong to the variable heavy domain.
    """
    from abnumber import Chain  # type: ignore[import]

    chain = Chain(seq, scheme="imgt")
    # chain.seq gives only the residues that AbNumber assigned to VH positions
    vh_seq = chain.seq
    return vh_seq


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract VH-domain-only sequences from raw PDB FASTAs using AbNumber.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--input-dir", required=True, type=Path,
                        help="Directory containing input FASTAs (one sequence per file).")
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="Directory to write VH-only FASTAs.")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    fasta_files = sorted(args.input_dir.glob("*.fasta"))
    if not fasta_files:
        print(f"ERROR: No .fasta files found in {args.input_dir}", file=sys.stderr)
        return 1

    print(f"Processing {len(fasta_files)} FASTAs from {args.input_dir}")
    print(f"Output: {args.output_dir}")
    print()

    success = 0
    failed = 0
    trimmed_report = []

    for fasta_path in fasta_files:
        pdb_id = fasta_path.stem
        records = parse_fasta(fasta_path)
        if not records:
            print(f"  SKIP [{pdb_id}]: empty FASTA", file=sys.stderr)
            failed += 1
            continue

        header, raw_seq = next(iter(records.items()))

        try:
            vh_seq = extract_vh_sequence(raw_seq)
        except Exception as e:
            print(f"  FAIL [{pdb_id}]: AbNumber error: {e}", file=sys.stderr)
            failed += 1
            continue

        # Write VH-only FASTA
        out_path = args.output_dir / f"{pdb_id}.fasta"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(f">{header}\n{vh_seq}\n")

        n_trimmed = len(raw_seq) - len(vh_seq)
        if n_trimmed > 0:
            trimmed_report.append((pdb_id, len(raw_seq), len(vh_seq), n_trimmed))

        success += 1

    print(f"\nResults: {success} success, {failed} failed")
    if trimmed_report:
        print(f"\nTrimmed {len(trimmed_report)} sequences (removed non-VH residues):")
        print(f"  {'target':<12} {'raw':>4} {'vh':>4} {'trimmed':>7}")
        for pdb_id, raw_len, vh_len, trim in trimmed_report:
            print(f"  {pdb_id:<12} {raw_len:>4} {vh_len:>4} {trim:>7}")
    else:
        print("\nNo sequences needed trimming (all were already VH-only).")

    return 0


if __name__ == "__main__":
    sys.exit(main())
