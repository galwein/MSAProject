#!/usr/bin/env python3
"""
matches_to_fasta.py

Convert matches.csv (output of mmseqs_cdr_search.py search) into a FASTA file
of full-length variable-region amino-acid sequences.

Full-chain AA is reconstructed by concatenating the per-region AIRR columns:
    fwr1_aa + cdr1_aa + fwr2_aa + cdr2_aa + fwr3_aa + cdr3_aa + fwr4_aa

The query sequence is always prepended as the first record so that build_a3m.py
can use --keeplength (which requires the reference to be first).
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

import pandas as pd


REQUIRED_REGION_COLS = ["fwr1_aa", "cdr1_aa", "fwr2_aa", "cdr2_aa", "fwr3_aa", "cdr3_aa"]
OPTIONAL_REGION_COLS = ["fwr4_aa"]


def reconstruct_sequence(row: pd.Series) -> str:
    """
    Concatenate per-region AA columns into a full variable-region sequence.
    All REQUIRED_REGION_COLS must be non-empty; fwr4_aa is optional (frequently
    absent in OAS data) and appended only when present.
    """
    parts = []
    for col in REQUIRED_REGION_COLS:
        val = row.get(col, "")
        if pd.isna(val) or val == "":
            return ""
        parts.append(str(val))
    for col in OPTIONAL_REGION_COLS:
        val = row.get(col, "")
        if not pd.isna(val) and val != "":
            parts.append(str(val))
    return "".join(parts)


def load_matches(matches_csv: str) -> pd.DataFrame:
    df = pd.read_csv(matches_csv, low_memory=False)
    missing_required = [c for c in REQUIRED_REGION_COLS if c not in df.columns]
    if missing_required:
        print(
            f"WARNING: matches.csv is missing required region columns: {missing_required}. "
            "Rows that lack any of these will be skipped.",
            file=sys.stderr,
        )
    return df


def build_hit_records(df: pd.DataFrame, max_hits: Optional[int]) -> list[tuple[str, str, float]]:
    """
    Returns a list of (header, sequence, match_identity) tuples for valid hits,
    deduplicated by sequence (highest match_identity wins).
    """
    seen: dict[str, tuple[str, float]] = {}

    for _, row in df.iterrows():
        seq = reconstruct_sequence(row)
        if not seq:
            continue

        identity = float(row.get("match_identity", 0.0))
        seq_id = str(row.get("sequence_id", row.name))
        header = f"{seq_id}|{identity:.2f}"

        if seq not in seen or identity > seen[seq][1]:
            seen[seq] = (header, identity)

    records = [(header, seq, ident) for seq, (header, ident) in seen.items()]
    records.sort(key=lambda x: x[2], reverse=True)

    if max_hits is not None:
        records = records[:max_hits]

    return records


def read_query_from_fasta(fasta_path: str) -> tuple[str, str]:
    """Read the first sequence from a FASTA file. Returns (header, sequence)."""
    header = None
    seq_parts = []
    with open(fasta_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if header is not None:
                    break
                header = line[1:].strip()
            else:
                seq_parts.append(line)
    if header is None:
        raise ValueError(f"No sequences found in query FASTA: {fasta_path}")
    return header, "".join(seq_parts)


def write_fasta(records: list[tuple[str, str]], output_path: str) -> None:
    with open(output_path, "w", encoding="utf-8") as f:
        for header, seq in records:
            f.write(f">{header}\n{seq}\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Convert matches.csv from mmseqs_cdr_search.py into a FASTA of "
            "full-length variable-region AA sequences, with the query prepended first."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Query sequence provided inline
  python3 matches_to_fasta.py \\
      --matches matches.csv \\
      --query-seq EVQLVESGGG... \\
      --query-id myNanobody_A \\
      --output hits.fasta

  # Query sequence from a FASTA file (uses first record)
  python3 matches_to_fasta.py \\
      --matches matches.csv \\
      --query-fasta query.fasta \\
      --output hits.fasta \\
      --max-hits 500
""",
    )

    parser.add_argument("--matches", required=True, help="Path to matches.csv from mmseqs_cdr_search.py search.")
    parser.add_argument("--output", required=True, help="Output FASTA file path.")

    query_group = parser.add_mutually_exclusive_group(required=True)
    query_group.add_argument(
        "--query-seq",
        metavar="SEQ",
        help="Query amino-acid sequence (prepended as first FASTA record).",
    )
    query_group.add_argument(
        "--query-fasta",
        metavar="FILE",
        help="FASTA file containing the query sequence (first record is used).",
    )

    parser.add_argument(
        "--query-id",
        metavar="ID",
        default="query",
        help="FASTA header for the query record (default: 'query'). "
             "Ignored when --query-fasta is used (header comes from the file).",
    )
    parser.add_argument(
        "--max-hits",
        type=int,
        default=None,
        metavar="N",
        help="Maximum number of hit sequences to include (after deduplication). "
             "Default: no limit.",
    )

    args = parser.parse_args()

    # Resolve query sequence
    if args.query_seq:
        query_header = args.query_id
        query_seq = args.query_seq.strip()
    else:
        query_header, query_seq = read_query_from_fasta(args.query_fasta)

    if not query_seq:
        print("ERROR: Query sequence is empty.", file=sys.stderr)
        return 1

    # Load matches
    print(f"Loading matches from: {args.matches}", file=sys.stderr)
    df = load_matches(args.matches)
    print(f"  {len(df)} rows in matches.csv", file=sys.stderr)

    # Build hit records
    records = build_hit_records(df, args.max_hits)
    print(f"  {len(records)} unique full-length sequences after deduplication", file=sys.stderr)

    if not records:
        print(
            "WARNING: No valid hit sequences found (all rows may be missing region columns). "
            "Output will contain only the query sequence.",
            file=sys.stderr,
        )

    # Assemble output: query first, then hits
    output_records = [(query_header, query_seq)] + [(h, s) for h, s, _ in records]

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    write_fasta(output_records, args.output)

    print(
        f"Wrote {len(output_records)} sequences to: {args.output} "
        f"(1 query + {len(records)} hits)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
