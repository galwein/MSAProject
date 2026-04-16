#!/usr/bin/env python3
"""Compare MSA hit counts between two search result directories.

Usage:
    python3 scripts/analysis/compare_msa_hits.py results/msa results/msa_k5
"""
import sys
from pathlib import Path


def count_seqs(fasta: Path) -> int:
    if not fasta.exists():
        return 0
    return sum(1 for line in fasta.open() if line.startswith(">"))


def main():
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} <dir_a> <dir_b>", file=sys.stderr)
        sys.exit(1)

    dir_a, dir_b = Path(sys.argv[1]), Path(sys.argv[2])

    # Collect IDs from both dirs
    ids_a = {d.name for d in dir_a.iterdir() if d.is_dir() and not d.name.startswith(".")}
    ids_b = {d.name for d in dir_b.iterdir() if d.is_dir() and not d.name.startswith(".")}
    all_ids = sorted(ids_a | ids_b)

    rows = []
    for pdb_id in all_ids:
        a = count_seqs(dir_a / pdb_id / "hits.fasta")
        b = count_seqs(dir_b / pdb_id / "hits.fasta")
        rows.append((pdb_id, a, b, b - a))

    # Sort by diff descending
    rows.sort(key=lambda r: r[3], reverse=True)

    # Print
    ha, hb = dir_a.name, dir_b.name
    print(f"{'pdb_id':<12} {ha:>8} {hb:>8} {'diff':>8}")
    print("-" * 40)
    for pdb_id, a, b, diff in rows:
        print(f"{pdb_id:<12} {a:>8} {b:>8} {diff:>8}")

    # Summary
    total_a = sum(r[1] for r in rows)
    total_b = sum(r[2] for r in rows)
    gained = sum(1 for r in rows if r[3] > 0)
    lost = sum(1 for r in rows if r[3] < 0)
    tied = sum(1 for r in rows if r[3] == 0)
    print("-" * 40)
    print(f"{'TOTAL':<12} {total_a:>8} {total_b:>8} {total_b - total_a:>8}")
    print(f"\n{hb} better: {gained}  |  {ha} better: {lost}  |  tied: {tied}  |  total: {len(rows)}")


if __name__ == "__main__":
    main()
