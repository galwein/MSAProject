#!/usr/bin/env python3
"""
Merge AF3 data-pipeline MSA with custom CDR MSA.

Takes the deep unpairedMsa from AF3's _data.json (jackhmmer/hhblits hits)
and appends our CDR-specific A3M hits below it. Outputs new job JSONs
ready for AF3 inference with the merged MSA in the unpairedMsa field.

Usage:
    python3 merge_msas.py \
        --data-pipeline-dir results/data_pipeline_subset36 \
        --cdr-msa-dir results/msa_k5 \
        --job-template-dir data/benchAbsGray/af3_jobs_subset36_custom_msa \
        --output-dir data/benchAbsGray/af3_jobs_subset36_merged_msa

Only targets that have BOTH a data pipeline JSON and a CDR A3M with hits
(>2 lines) will get merged job JSONs.
"""

import argparse
import json
import os
import sys
from pathlib import Path


def load_data_pipeline_msa(data_json_path: str) -> str:
    """Extract the unpairedMsa from an AF3 data pipeline JSON."""
    with open(data_json_path, "r") as f:
        data = json.load(f)
    sequences = data.get("sequences", [])
    for seq_entry in sequences:
        protein = seq_entry.get("protein", {})
        msa = protein.get("unpairedMsa", "")
        if msa:
            return msa
    return ""


def replace_query_in_msa(msa: str, correct_query: str) -> str:
    """Replace the first (query) sequence in an A3M with the correct query.

    AF3 validates that the first MSA sequence matches the job JSON query.
    The data pipeline may have used a slightly different sequence (e.g.
    CSV-derived vs PDB VH-extracted), so we patch it here.
    """
    lines = msa.split("\n")
    # Find the first sequence line (line after first header)
    for i, line in enumerate(lines):
        if i == 0:
            continue  # skip first header
        if not line.startswith(">") and line.strip():
            if line.strip() != correct_query:
                lines[i] = correct_query
            break
    return "\n".join(lines)


def load_cdr_a3m(a3m_path: str) -> str:
    """Load CDR A3M file content, skipping the query sequence (first entry)."""
    with open(a3m_path, "r") as f:
        lines = f.readlines()

    # Skip the first entry (query header + sequence)
    # Find the second '>' which starts the first hit
    hit_start = None
    for i, line in enumerate(lines):
        if line.startswith(">") and i > 0:
            hit_start = i
            break

    if hit_start is None:
        return ""  # No hits beyond query

    return "".join(lines[hit_start:])


def merge_msas(data_pipeline_msa: str, cdr_hits: str) -> str:
    """Merge data pipeline MSA with CDR hits.

    Appends CDR hits below the data pipeline MSA.
    Deduplication by header is optional — AF3 handles redundant sequences fine.
    """
    merged = data_pipeline_msa.rstrip("\n")
    if cdr_hits.strip():
        merged += "\n" + cdr_hits.rstrip("\n") + "\n"
    else:
        merged += "\n"
    return merged


def main():
    parser = argparse.ArgumentParser(description="Merge AF3 data-pipeline MSA with custom CDR MSA")
    parser.add_argument("--data-pipeline-dir", required=True,
                        help="Directory with AF3 data pipeline outputs (target/target_data.json)")
    parser.add_argument("--cdr-msa-dir", required=True,
                        help="Directory with CDR A3Ms (target/hits.a3m)")
    parser.add_argument("--job-template-dir", required=True,
                        help="Directory with job JSON templates (to get sequence + other fields)")
    parser.add_argument("--output-dir", required=True,
                        help="Output directory for merged job JSONs")
    parser.add_argument("--min-cdr-hits", type=int, default=1,
                        help="Minimum CDR hits to include (default: 1)")
    args = parser.parse_args()

    dp_dir = Path(args.data_pipeline_dir)
    cdr_dir = Path(args.cdr_msa_dir)
    template_dir = Path(args.job_template_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Find all targets with data pipeline output
    dp_targets = {}
    for subdir in sorted(dp_dir.iterdir()):
        if not subdir.is_dir():
            continue
        target = subdir.name
        data_json = subdir / f"{target}_data.json"
        if data_json.exists():
            dp_targets[target] = data_json

    print(f"Data pipeline targets: {len(dp_targets)}", file=sys.stderr)

    merged_count = 0
    skipped_no_cdr = []
    skipped_no_template = []

    for target, data_json_path in sorted(dp_targets.items()):
        # Find CDR A3M (try target as-is, or without suffix)
        cdr_a3m_path = cdr_dir / target / "hits.a3m"
        if not cdr_a3m_path.exists():
            # Try base name without _0/_1 suffix
            base = target.rsplit("_", 1)[0]
            cdr_a3m_path = cdr_dir / base / "hits.a3m"

        if not cdr_a3m_path.exists():
            skipped_no_cdr.append(target)
            continue

        # Check A3M has hits beyond query
        cdr_hits = load_cdr_a3m(str(cdr_a3m_path))
        n_cdr_seqs = cdr_hits.count(">") if cdr_hits else 0
        if n_cdr_seqs < args.min_cdr_hits:
            skipped_no_cdr.append(target)
            continue

        # Find job template (supports both dir/target.json and target.json)
        template_path = template_dir / target / f"{target}.json"
        if not template_path.exists():
            template_path = template_dir / f"{target}.json"
        if not template_path.exists():
            skipped_no_template.append(target)
            continue

        # Load data pipeline MSA
        dp_msa = load_data_pipeline_msa(str(data_json_path))
        if not dp_msa:
            print(f"  WARNING: {target} has empty data pipeline MSA, skipping", file=sys.stderr)
            continue

        # Load template and update unpairedMsa
        with open(template_path, "r") as f:
            job = json.load(f)

        # Get the query sequence from the job JSON
        query_seq = None
        for seq_entry in job.get("sequences", []):
            if "protein" in seq_entry:
                query_seq = seq_entry["protein"].get("sequence", "")
                break

        # Patch the data pipeline MSA query to match the job JSON sequence
        if query_seq:
            dp_msa = replace_query_in_msa(dp_msa, query_seq)

        # Merge
        merged_msa = merge_msas(dp_msa, cdr_hits)

        # Find the protein sequence entry and set merged MSA
        for seq_entry in job.get("sequences", []):
            if "protein" in seq_entry:
                seq_entry["protein"]["unpairedMsa"] = merged_msa
                break

        # Write output (in subdir to match AF3 input format)
        out_subdir = output_dir / target
        out_subdir.mkdir(parents=True, exist_ok=True)
        out_path = out_subdir / f"{target}.json"
        with open(out_path, "w") as f:
            json.dump(job, f, indent=2)

        dp_lines = dp_msa.count("\n")
        dp_seqs = dp_lines // 2
        print(f"  {target}: DP={dp_seqs} seqs + CDR={n_cdr_seqs} seqs → merged", file=sys.stderr)
        merged_count += 1

    print(f"\n{'='*60}", file=sys.stderr)
    print(f"Merged: {merged_count} targets", file=sys.stderr)
    if skipped_no_cdr:
        print(f"Skipped (no CDR hits): {len(skipped_no_cdr)} — {skipped_no_cdr}", file=sys.stderr)
    if skipped_no_template:
        print(f"Skipped (no template): {len(skipped_no_template)} — {skipped_no_template}", file=sys.stderr)
    print(f"Output: {output_dir}", file=sys.stderr)


if __name__ == "__main__":
    main()
