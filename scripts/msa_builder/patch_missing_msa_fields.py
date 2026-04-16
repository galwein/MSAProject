#!/usr/bin/env python3
"""
patch_missing_msa_fields.py

Fix AF3 custom-MSA job JSONs that are missing pairedMsa and/or templates.
AF3 requires all three fields (unpairedMsa, pairedMsa, templates) when any
custom MSA is provided.

Usage:
    python3 patch_missing_msa_fields.py /path/to/af3_jobs_nb_alone
    python3 patch_missing_msa_fields.py /path/to/af3_jobs_nb_alone --dry-run
"""

import argparse
import json
import sys
from pathlib import Path


def patch_json(json_path: Path, dry_run: bool = False) -> bool:
    """Patch a single JSON file. Returns True if modified."""
    with open(json_path, encoding="utf-8") as f:
        job = json.load(f)

    modified = False
    for entry in job.get("sequences", []):
        protein = entry.get("protein")
        if protein is None:
            continue
        if "unpairedMsa" in protein:
            if "pairedMsa" not in protein:
                protein["pairedMsa"] = ""
                modified = True
            if "templates" not in protein:
                protein["templates"] = []
                modified = True

    if modified and not dry_run:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(job, f, indent=4)

    return modified


def main():
    parser = argparse.ArgumentParser(description="Patch AF3 job JSONs with missing pairedMsa/templates fields.")
    parser.add_argument("jobs_dir", help="Root directory containing job subfolders with .json files.")
    parser.add_argument("--dry-run", action="store_true", help="Report what would be changed without writing.")
    args = parser.parse_args()

    jobs_dir = Path(args.jobs_dir)
    if not jobs_dir.is_dir():
        print(f"ERROR: Not a directory: {jobs_dir}", file=sys.stderr)
        return 1

    patched = 0
    skipped = 0
    for json_path in sorted(jobs_dir.rglob("*.json")):
        was_modified = patch_json(json_path, dry_run=args.dry_run)
        if was_modified:
            patched += 1
            prefix = "[DRY RUN] Would patch" if args.dry_run else "Patched"
            print(f"  {prefix}: {json_path.name}")
        else:
            skipped += 1

    print(f"\nDone. Patched: {patched}, Already OK: {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
