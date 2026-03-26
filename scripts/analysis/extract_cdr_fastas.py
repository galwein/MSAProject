#!/usr/bin/env python3
"""
Extract per-CDR FASTA files (query + matched sequences) for each nanobody.

Usage:
  python3 extract_cdr_fastas.py --cdrs-tsv data/benchfold/cdrs.tsv --results-dir results/msa
  python3 extract_cdr_fastas.py --cdrs-tsv data/benchfold/cdrs.tsv --results-dir results/msa --pdb-ids 7XLD 8AV2 9G2G

Output per PDB (inside results/msa/<PDB>/):
  cdr1_sequences.fasta  — query CDR1 + all matched CDR1s
  cdr2_sequences.fasta  — query CDR2 + all matched CDR2s
  cdr3_sequences.fasta  — query CDR3 + all matched CDR3s
"""

import argparse
import csv
import os


def read_cdrs_tsv(path):
    """Return dict: pdb_id -> {cdr1, cdr2, cdr3}"""
    entries = {}
    with open(path) as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            pdb = row['pdb_id']
            entries[pdb] = {
                'cdr1': row.get('cdr1', '').strip(),
                'cdr2': row.get('cdr2', '').strip(),
                'cdr3': row.get('cdr3', '').strip(),
            }
    return entries


def extract_matched_cdrs(matches_csv):
    """Return dict: {cdr1: [seqs], cdr2: [seqs], cdr3: [seqs]} from matches.csv,
    filtered by source_cdr so only rows matched via that CDR query are included."""
    cdrs = {'cdr1': set(), 'cdr2': set(), 'cdr3': set()}
    with open(matches_csv) as f:
        reader = csv.DictReader(f)
        for row in reader:
            source = row.get('source_cdr', '').strip()
            if source in cdrs:
                col = f'matched_{source}'
                if col in row and row[col].strip():
                    cdrs[source].add(row[col].strip())
    return {k: sorted(v) for k, v in cdrs.items()}


def write_cdr_fasta(output_path, query_seq, matched_seqs, cdr_name, pdb_id):
    """Write FASTA with query as first entry, then unique matched sequences."""
    with open(output_path, 'w') as f:
        f.write(f">query_{pdb_id}_{cdr_name}\n{query_seq}\n")
        for i, seq in enumerate(matched_seqs, 1):
            f.write(f">match_{i}_{cdr_name}\n{seq}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cdrs-tsv', required=True, help='Path to cdrs.tsv manifest')
    ap.add_argument('--results-dir', required=True, help='Path to results/msa/ directory')
    ap.add_argument('--pdb-ids', nargs='*', help='Specific PDB IDs to process (default: all)')
    args = ap.parse_args()

    entries = read_cdrs_tsv(args.cdrs_tsv)

    pdb_ids = args.pdb_ids if args.pdb_ids else sorted(entries.keys())

    for pdb_id in pdb_ids:
        if pdb_id not in entries:
            print(f"SKIP: {pdb_id} not found in {args.cdrs_tsv}")
            continue

        pdb_dir = os.path.join(args.results_dir, pdb_id)
        matches_csv = os.path.join(pdb_dir, 'matches.csv')

        if not os.path.isfile(matches_csv):
            print(f"SKIP: {pdb_id} — no matches.csv at {matches_csv}")
            continue

        query = entries[pdb_id]
        matched = extract_matched_cdrs(matches_csv)

        written = []
        for cdr in ('cdr1', 'cdr2', 'cdr3'):
            query_seq = query[cdr]
            if not query_seq:
                continue

            out_path = os.path.join(pdb_dir, f'{cdr}_sequences.fasta')
            write_cdr_fasta(out_path, query_seq, matched[cdr], cdr.upper(), pdb_id)
            written.append(f"{cdr}({1 + len(matched[cdr])})")

        if written:
            print(f"{pdb_id}: {', '.join(written)}")
        else:
            print(f"{pdb_id}: no CDR sequences to write")


if __name__ == '__main__':
    main()
