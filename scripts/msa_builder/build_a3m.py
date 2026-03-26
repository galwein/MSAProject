#!/usr/bin/env python3
"""
build_a3m.py

Build an A3M multiple-sequence alignment from a FASTA file using mafft.

The first sequence in the input FASTA is treated as the query (reference).
mafft --keeplength is used so the query row has no gap characters — a hard
requirement for AlphaFold3's unpairedMsa / pairedMsa A3M format.

Aligned FASTA → A3M conversion rules (standard A3M convention):
  - Query row  : written as-is (uppercase, no gaps by construction with --keeplength)
  - Hit rows   : columns that are gaps in the QUERY are deletion columns (written as '-')
                 columns that are insertions RELATIVE TO the query are written lowercase
                 all other residues are written uppercase
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def check_mafft() -> bool:
    try:
        result = subprocess.run(["mafft", "--version"], capture_output=True, text=True)
        return result.returncode == 0
    except FileNotFoundError:
        return False


def run_mafft(input_fasta: str, threads: int) -> str:
    """
    Run mafft with --keeplength --add and return the aligned FASTA as a string.
    --keeplength requires --add: the first sequence (query) is written to a
    separate file as the "existing alignment", and the remaining sequences
    are added to it.  This guarantees no gaps in the query row.
    --reorder: keep query first regardless of score ordering.
    """
    # Split query (first record) from hits
    records = []
    current_header = None
    current_parts: list[str] = []
    with open(input_fasta, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            if not line:
                continue
            if line.startswith(">"):
                if current_header is not None:
                    records.append((current_header, "".join(current_parts)))
                current_header = line
                current_parts = []
            else:
                current_parts.append(line)
    if current_header is not None:
        records.append((current_header, "".join(current_parts)))

    if len(records) < 2:
        # Nothing to align — just return the single sequence
        return "\n".join(f"{h}\n{s}" for h, s in records) + "\n"

    # Write query (reference alignment) and hits to separate temp files
    query_file = tempfile.NamedTemporaryFile(
        mode="w", suffix=".fasta", delete=False, encoding="utf-8"
    )
    hits_file = tempfile.NamedTemporaryFile(
        mode="w", suffix=".fasta", delete=False, encoding="utf-8"
    )
    try:
        query_file.write(f"{records[0][0]}\n{records[0][1]}\n")
        query_file.close()
        for header, seq in records[1:]:
            hits_file.write(f"{header}\n{seq}\n")
        hits_file.close()

        cmd = [
            "mafft",
            "--quiet",
            "--keeplength",
            "--thread", str(threads),
            "--add", hits_file.name,
            query_file.name,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print("ERROR: mafft failed.", file=sys.stderr)
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            raise subprocess.CalledProcessError(result.returncode, cmd)
        return result.stdout
    finally:
        Path(query_file.name).unlink(missing_ok=True)
        Path(hits_file.name).unlink(missing_ok=True)


def parse_fasta_str(fasta_str: str) -> list[tuple[str, str]]:
    """Parse a FASTA string into a list of (header, sequence) tuples."""
    records: list[tuple[str, str]] = []
    current_header = None
    current_seq_parts: list[str] = []

    for line in fasta_str.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            if current_header is not None:
                records.append((current_header, "".join(current_seq_parts)))
            current_header = line[1:]
            current_seq_parts = []
        else:
            current_seq_parts.append(line)

    if current_header is not None:
        records.append((current_header, "".join(current_seq_parts)))

    return records


def fasta_to_a3m(records: list[tuple[str, str]]) -> str:
    """
    Convert aligned FASTA records (from mafft --keeplength) to A3M format.

    With --keeplength the alignment columns are defined by the first (query) sequence.
    For each hit:
      - Positions where query has a gap ('-') are deletion columns in the hit → keep as '-'
      - Positions where query has a residue:
          * hit has a residue → uppercase
          * hit has a gap     → written as '-' (standard deletion in A3M)

    Insertions relative to the query manifest as lowercase in the hit sequences
    when mafft uses --keeplength; those positions correspond to '-' in the query.
    We emit them as lowercase (standard A3M insertion notation).
    """
    if not records:
        return ""

    query_header, query_seq = records[0]
    lines: list[str] = []

    # Query row — no gaps by construction, written uppercase as-is
    lines.append(f">{query_header}")
    lines.append(query_seq.replace("-", "").upper())

    # Determine which columns are "insertion" columns (gap in query)
    query_positions = [c != "-" for c in query_seq]

    for header, seq in records[1:]:
        if len(seq) != len(query_seq):
            print(
                f"WARNING: sequence '{header}' has length {len(seq)} but alignment "
                f"width is {len(query_seq)}. Skipping.",
                file=sys.stderr,
            )
            continue

        a3m_chars: list[str] = []
        for is_query_col, q_char, h_char in zip(query_positions, query_seq, seq):
            if is_query_col:
                # Aligned column: emit residue or deletion marker
                if h_char == "-":
                    a3m_chars.append("-")
                else:
                    a3m_chars.append(h_char.upper())
            else:
                # Insertion column (gap in query): emit lowercase or skip gap
                if h_char != "-":
                    a3m_chars.append(h_char.lower())
                # gap-in-gap: skip (not emitted in A3M)

        lines.append(f">{header}")
        lines.append("".join(a3m_chars))

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build an A3M alignment from a FASTA file using mafft. "
            "The first sequence in the FASTA is treated as the query (reference row)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 build_a3m.py --input hits.fasta --output hits.a3m
  python3 build_a3m.py --input hits.fasta --output hits.a3m --threads 8
""",
    )

    parser.add_argument("--input", required=True, help="Input FASTA file (query must be first record).")
    parser.add_argument("--output", required=True, help="Output A3M file path.")
    parser.add_argument(
        "--threads",
        type=int,
        default=4,
        help="Number of threads for mafft (default: 4).",
    )

    args = parser.parse_args()

    if not check_mafft():
        print("ERROR: mafft not found. Please install mafft and ensure it is on PATH.", file=sys.stderr)
        return 1

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"ERROR: Input FASTA not found: {args.input}", file=sys.stderr)
        return 1

    # Count sequences so we can give useful feedback
    with open(args.input, encoding="utf-8") as f:
        n_seqs = sum(1 for line in f if line.startswith(">"))

    print(f"Running mafft on {n_seqs} sequences ({args.input}) ...", file=sys.stderr)

    if n_seqs == 1:
        # Nothing to align — write a single-sequence A3M directly
        print("  Only one sequence (query). Writing trivial A3M.", file=sys.stderr)
        with open(args.input, encoding="utf-8") as f:
            raw = f.read()
        records = parse_fasta_str(raw)
        a3m_content = fasta_to_a3m(records)
    else:
        aligned_fasta = run_mafft(args.input, args.threads)
        records = parse_fasta_str(aligned_fasta)
        print(f"  mafft returned {len(records)} aligned sequences.", file=sys.stderr)
        a3m_content = fasta_to_a3m(records)

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(a3m_content)

    a3m_seqs = a3m_content.count("\n>") + (1 if a3m_content.startswith(">") else 0)
    print(f"Wrote A3M with {a3m_seqs} sequences to: {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
