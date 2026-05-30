#!/usr/bin/env python3
"""
batch_rmsd.py

Compute CDR RMSDs for all AF3 prediction jobs against crystal structures.

Usage:
  python3 batch_rmsd.py \
      --af-dir /path/to/nb_alone_fulldb \
      --xtal-dir /path/to/Xtal/nanobody/bound \
      --output rmsd_results.csv \
      [--true-chain H] [--af-chain A] [--scheme imgt]

The script:
  1. Scans --af-dir for job folders (job_<pdb>_<n>_<date>/)
  2. Finds the best-ranked model CIF (or the single _model.cif)
  3. Matches to crystal structure in --xtal-dir (renum_<pdb>_<n>.pdb or <pdb>_<n>.pdb)
  4. Runs get_af_cdrs_rmsd logic and writes CSV
"""

import argparse
import csv
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Reuse functions from get_af_cdrs_rmsd.py
SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from get_af_cdrs_rmsd import (
    load_structure,
    get_chain,
    chain_residues_and_seq,
    cdr_indices_from_abnumber,
    superimpose_af_to_true,
    cdr_coords,
    rmsd,
)


def find_xtal(xtal_dirs: List[Path], pdb_id: str) -> Optional[Path]:
    """Find crystal structure PDB for a given pdb_id (e.g. '7nxx_0').
    Searches across multiple xtal directories (e.g. bound/ and unbound/)."""
    for xtal_dir in xtal_dirs:
        candidates = [
            xtal_dir / f"renum_{pdb_id}.pdb",
            xtal_dir / f"{pdb_id}.pdb",
            xtal_dir / f"renum_renamed_{pdb_id}.pdb",
        ]
        for c in candidates:
            if c.exists():
                return c
    return None


def _find_best_from_ranking(base_dir: Path, ranking: Path) -> Tuple[Optional[Path], Optional[int], Optional[int]]:
    """Parse ranking CSV and return the best model CIF under base_dir."""
    best_score = -1
    best_seed, best_sample = 1, 0
    with open(ranking) as f:
        reader = csv.DictReader(f)
        for row in reader:
            score = float(row["ranking_score"])
            if score > best_score:
                best_score = score
                best_seed = int(row["seed"])
                best_sample = int(row["sample"])
    subdir = base_dir / f"seed-{best_seed}_sample-{best_sample}"
    cifs = list(subdir.glob("*.cif"))
    if cifs:
        return cifs[0], best_seed, best_sample
    return None, None, None


def find_best_model(job_dir: Path) -> Tuple[Optional[Path], Optional[int], Optional[int]]:
    """Find the model CIF file in a job directory.
    Returns (cif_path, best_seed, best_sample). seed/sample are None for single-model jobs.
    Handles extra nesting (e.g. target/target/model.cif) by recursing one level."""
    # Single model CIF (nb-alone jobs)
    cifs = list(job_dir.glob("*_model.cif"))
    if cifs:
        return cifs[0], None, None
    # Check for nested directory with same name (AF3 MSA output structure)
    nested = job_dir / job_dir.name
    if nested.is_dir():
        nested_cifs = list(nested.glob("*_model.cif"))
        if nested_cifs:
            return nested_cifs[0], None, None
        nested_ranking = nested / (nested.name + "_ranking_scores.csv")
        if nested_ranking.exists():
            return _find_best_from_ranking(nested, nested_ranking)
    # Seed/sample subdirectories — find best from ranking CSV
    ranking = job_dir / (job_dir.name + "_ranking_scores.csv")
    if ranking.exists():
        return _find_best_from_ranking(job_dir, ranking)
    return None, None, None


def extract_confidence_metrics(job_dir: Path, best_seed: Optional[int] = None,
                               best_sample: Optional[int] = None) -> Dict[str, float]:
    """Extract pTM and ranking_score from AF3 summary confidence JSON."""
    metrics = {"ptm": math.nan, "ranking_score": math.nan}

    # Search in job_dir and nested dir (for AF3 MSA output structure)
    search_dirs = [job_dir]
    nested = job_dir / job_dir.name
    if nested.is_dir():
        search_dirs.insert(0, nested)

    candidates = []
    for d in search_dirs:
        if best_seed is not None and best_sample is not None:
            subdir = d / f"seed-{best_seed}_sample-{best_sample}"
            candidates.extend(subdir.glob("*_summary_confidences*.json"))
        candidates.extend(d.glob("*_summary_confidences.json"))
        candidates.extend(d.glob("*_summary_confidences_*.json"))

    for conf_file in candidates:
        try:
            with open(conf_file) as f:
                data = json.load(f)
            ptm = data.get("ptm")
            if ptm is not None:
                metrics["ptm"] = ptm
            rs = data.get("ranking_score")
            if rs is not None:
                metrics["ranking_score"] = rs
            break
        except (json.JSONDecodeError, OSError):
            continue

    return metrics


def compute_rmsd_for_job(xtal_path: Path, af_path: Path, true_chain_id: str,
                         af_chain_id: str, scheme: str) -> dict:
    """Compute fit + CDR RMSDs for one job. Returns dict with metrics."""
    result = {
        "status": "success",
        "fit_rmsd": math.nan,
        "cdr1_ca_rmsd": math.nan,
        "cdr2_ca_rmsd": math.nan,
        "cdr3_ca_rmsd": math.nan,
        "cdr1_allatom_rmsd": math.nan,
        "cdr2_allatom_rmsd": math.nan,
        "cdr3_allatom_rmsd": math.nan,
        "error": "",
    }
    try:
        true_struct = load_structure(str(xtal_path))
        af_struct = load_structure(str(af_path))

        true_chain = get_chain(true_struct, true_chain_id)
        af_chain = get_chain(af_struct, af_chain_id)

        true_res, true_seq = chain_residues_and_seq(true_chain)
        af_res, af_seq = chain_residues_and_seq(af_chain)

        cdrs = cdr_indices_from_abnumber(true_seq, scheme)
        fit_rms = superimpose_af_to_true(true_res, af_res)
        result["fit_rmsd"] = fit_rms

        for i, name in enumerate(["CDR1", "CDR2", "CDR3"]):
            idxs = cdrs[name]
            Pca, Qca, nca = cdr_coords(true_res, af_res, idxs, mode="ca")
            Pall, Qall, nall = cdr_coords(true_res, af_res, idxs, mode="all")
            result[f"cdr{i+1}_ca_rmsd"] = rmsd(Pca, Qca)
            result[f"cdr{i+1}_allatom_rmsd"] = rmsd(Pall, Qall)

    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)

    return result


def main():
    parser = argparse.ArgumentParser(description="Batch CDR RMSD computation for AF3 jobs.")
    parser.add_argument("--af-dir", required=True, help="Directory containing AF3 job output folders.")
    parser.add_argument("--xtal-dir", required=True, nargs="+",
                        help="One or more directories containing crystal structure PDBs.")
    parser.add_argument("--output", required=True, help="Output CSV path.")
    parser.add_argument("--true-chain", default="H", help="Chain ID in crystal structure (default: H).")
    parser.add_argument("--af-chain", default="A", help="Chain ID in AF3 output (default: A).")
    parser.add_argument("--scheme", default="imgt", help="Numbering scheme (default: imgt).")
    args = parser.parse_args()

    af_dir = Path(args.af_dir)
    xtal_dirs = [Path(d) for d in args.xtal_dir]

    # Find all job directories (support both "job_*" and simplified naming)
    job_dirs = sorted([d for d in af_dir.iterdir() if d.is_dir() and not d.name.startswith(".")])
    print(f"Found {len(job_dirs)} job directories in {af_dir}")

    fieldnames = ["pdb_id", "job_name", "status", "ptm", "ranking_score", "fit_rmsd",
                  "cdr1_ca_rmsd", "cdr2_ca_rmsd", "cdr3_ca_rmsd",
                  "cdr1_allatom_rmsd", "cdr2_allatom_rmsd", "cdr3_allatom_rmsd",
                  "xtal_path", "af_path", "error"]

    results = []
    for job_dir in job_dirs:
        # Extract pdb_id from job name
        # Format 1: job_7nxx_0_20260326_161551 -> 7nxx_0
        # Format 2: 7nxx_0 (simplified) -> 7nxx_0
        m = re.match(r"job_(\w+?)_(\d+)_\d{8}_\d{6}", job_dir.name)
        if m:
            pdb_id = m.group(1) + "_" + m.group(2)
        elif re.match(r"\w+_\d+$", job_dir.name):
            pdb_id = job_dir.name
        else:
            print(f"  Skipping {job_dir.name}: could not parse name")
            continue

        row = {"pdb_id": pdb_id, "job_name": job_dir.name}

        # Find crystal structure
        xtal_path = find_xtal(xtal_dirs, pdb_id)
        if xtal_path is None:
            row.update({"status": "no_xtal", "error": f"No crystal structure found for {pdb_id}"})
            results.append(row)
            print(f"  {pdb_id}: no crystal structure found")
            continue

        # Find AF model
        af_path, best_seed, best_sample = find_best_model(job_dir)
        if af_path is None:
            row.update({"status": "no_model", "error": f"No model CIF found in {job_dir.name}"})
            results.append(row)
            print(f"  {pdb_id}: no model CIF found")
            continue

        row["xtal_path"] = str(xtal_path)
        row["af_path"] = str(af_path)

        # Extract confidence metrics (pTM, ranking_score)
        conf = extract_confidence_metrics(job_dir, best_seed, best_sample)
        row.update(conf)

        # Compute RMSD
        metrics = compute_rmsd_for_job(xtal_path, af_path, args.true_chain, args.af_chain, args.scheme)
        row.update(metrics)
        results.append(row)

        status = metrics["status"]
        if status == "success":
            ptm_str = f"{conf['ptm']:.3f}" if not math.isnan(conf['ptm']) else "N/A"
            print(f"  {pdb_id}: fit={metrics['fit_rmsd']:.2f}  CDR3={metrics['cdr3_ca_rmsd']:.2f}  pTM={ptm_str}")
        else:
            print(f"  {pdb_id}: ERROR - {metrics['error']}")

    # Write CSV
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in results:
            writer.writerow({k: row.get(k, "") for k in fieldnames})

    success = sum(1 for r in results if r.get("status") == "success")
    print(f"\nDone. {success}/{len(results)} jobs computed. Output: {out_path}")


if __name__ == "__main__":
    main()
