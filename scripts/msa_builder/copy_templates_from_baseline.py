#!/usr/bin/env python3
"""
copy_templates_from_baseline.py

Copy the 'templates' (and optionally 'pairedMsa') field from baseline AF3
data JSONs into custom-MSA job JSONs.  This lets you keep AF3's structural
template information while using your own CDR3-driven unpairedMsa.

Matching is by job prefix: both baseline and custom jobs share the same
"job_{pdb}_{chain}_" prefix.

Usage
-----
  # Copy only templates (recommended first experiment)
  python3 copy_templates_from_baseline.py \
      --baseline-dir /path/to/baselines/nb_alone_fulldb \
      --custom-dir   /path/to/msa_injected/af3_jobs_nb_alone \
      --dry-run

  # Copy templates AND pairedMsa from baseline
  python3 copy_templates_from_baseline.py \
      --baseline-dir /path/to/baselines/nb_alone_fulldb \
      --custom-dir   /path/to/msa_injected/af3_jobs_nb_alone \
      --copy-paired-msa

  # Also process the min10 folder
  python3 copy_templates_from_baseline.py \
      --baseline-dir /path/to/baselines/nb_alone_fulldb \
      --custom-dir   /path/to/msa_injected/af3_jobs_nb_alone_min10 \
      --copy-paired-msa
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional


def extract_job_key(dirname: str) -> str:
    """
    Extract the nanobody key (e.g. '7nxx_0') from a job directory name.
    Handles:
      - 'job_7nxx_0'                  (old input dirs)
      - 'job_7nxx_0_20260326_161551'  (old result dirs)
      - '7nxx_0'                      (new simplified naming)
    """
    m = re.match(r"job_(\w+_\d+)", dirname)
    if m:
        return m.group(1)
    # New format: directory name IS the key (e.g. '7nxx_0')
    m2 = re.match(r"(\w+_\d+)$", dirname)
    return m2.group(1) if m2 else ""


def find_data_json(job_dir: Path) -> Optional[Path]:
    """Find the *_data.json file inside a baseline result directory."""
    candidates = list(job_dir.glob("*_data.json"))
    return candidates[0] if candidates else None


def find_job_json(job_dir: Path) -> Optional[Path]:
    """Find the single .json inside a custom-MSA input directory."""
    candidates = [p for p in job_dir.glob("*.json") if "_data" not in p.name]
    return candidates[0] if candidates else None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Copy templates (+ optionally pairedMsa) from baseline "
                    "AF3 data JSONs into custom-MSA job JSONs.",
    )
    parser.add_argument(
        "--baseline-dir", required=True,
        help="Baseline results directory (contains job_*/ subdirs with *_data.json).",
    )
    parser.add_argument(
        "--custom-dir", required=True,
        help="Custom-MSA input directory (contains job_*/ subdirs with *.json).",
    )
    parser.add_argument(
        "--copy-paired-msa", action="store_true",
        help="Also copy the baseline pairedMsa into the custom jobs.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Report what would be done without modifying files.",
    )
    args = parser.parse_args()

    baseline_dir = Path(args.baseline_dir)
    custom_dir = Path(args.custom_dir)

    # Index baseline jobs by key
    baseline_map: Dict[str, Path] = {}
    for d in sorted(baseline_dir.iterdir()):
        if not d.is_dir():
            continue
        key = extract_job_key(d.name)
        if key:
            data_json = find_data_json(d)
            if data_json:
                baseline_map[key] = data_json

    print(f"Indexed {len(baseline_map)} baseline jobs", file=sys.stderr)

    patched = 0
    skipped_no_baseline = []
    skipped_no_json = []
    errors = []

    for d in sorted(custom_dir.iterdir()):
        if not d.is_dir():
            continue
        key = extract_job_key(d.name)
        if not key:
            continue

        if key not in baseline_map:
            skipped_no_baseline.append(key)
            continue

        custom_json = find_job_json(d)
        if not custom_json:
            skipped_no_json.append(key)
            continue

        try:
            # Read baseline
            with open(baseline_map[key], encoding="utf-8") as f:
                bl = json.load(f)
            bl_protein = bl["sequences"][0]["protein"]
            templates = bl_protein.get("templates", [])
            paired_msa = bl_protein.get("pairedMsa", "")

            # Read custom
            with open(custom_json, encoding="utf-8") as f:
                cj = json.load(f)
            cu_protein = cj["sequences"][0]["protein"]

            # Report
            old_templates = cu_protein.get("templates", [])
            n_new = len(templates)
            n_old = len(old_templates)
            label = f"  {key}: templates {n_old} -> {n_new}"
            if args.copy_paired_msa:
                pm_len = len(paired_msa)
                label += f", pairedMsa -> {pm_len} chars"
            print(label)

            if args.dry_run:
                patched += 1
                continue

            # Inject
            cu_protein["templates"] = templates
            if args.copy_paired_msa:
                cu_protein["pairedMsa"] = paired_msa

            cj["sequences"][0]["protein"] = cu_protein
            with open(custom_json, "w", encoding="utf-8") as f:
                json.dump(cj, f, indent=4)
            patched += 1

        except Exception as e:
            errors.append((key, str(e)))

    # Summary
    print(f"\n{'[DRY RUN] ' if args.dry_run else ''}Patched: {patched}", file=sys.stderr)
    if skipped_no_baseline:
        print(f"Skipped (no baseline found): {len(skipped_no_baseline)} — {skipped_no_baseline}", file=sys.stderr)
    if skipped_no_json:
        print(f"Skipped (no JSON in custom dir): {len(skipped_no_json)} — {skipped_no_json}", file=sys.stderr)
    if errors:
        print(f"Errors: {len(errors)}", file=sys.stderr)
        for k, e in errors:
            print(f"  {k}: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
