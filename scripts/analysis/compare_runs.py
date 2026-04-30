#!/usr/bin/env python3
"""
compare_runs.py

Compare pTM and CDR3 RMSD across multiple AF3 runs for each nanobody.

Outputs:
  1. A grid of plots (one subplot per nanobody) showing pTM and CDR3 RMSD by run.
  2. A CSV indicating which run "won" for each nanobody on pTM and CDR3 RMSD.

Usage:
  python3 compare_runs.py \
      --csvs fulldb=/path/to/rmsd_fulldb.csv \
             nanodb_no_tpl=/path/to/rmsd_nanodb_no_templates.csv \
             nanodb_w_tpl=/path/to/rmsd_nanodb_with_templates.csv \
      --plot-out compare_grid.png \
      --csv-out compare_winners.csv
"""

import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def load_csv(path: str) -> dict:
    """Load a batch_rmsd CSV into a dict keyed by pdb_id."""
    rows = {}
    with open(path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["status"] != "success":
                continue
            pdb_id = row["pdb_id"]
            ptm_val = row.get("ptm", "")
            rows[pdb_id] = {
                "ptm": float(ptm_val) if ptm_val else math.nan,
                "cdr3_ca_rmsd": float(row["cdr3_ca_rmsd"]) if row["cdr3_ca_rmsd"] else math.nan,
            }
    return rows


def parse_csv_args(csv_args: list) -> dict:
    """Parse name=path pairs from --csvs argument."""
    runs = {}
    for arg in csv_args:
        if "=" not in arg:
            print(f"Error: --csvs argument must be name=path, got: {arg}", file=sys.stderr)
            sys.exit(1)
        name, path = arg.split("=", 1)
        runs[name] = path
    return runs


def main():
    parser = argparse.ArgumentParser(description="Compare pTM and CDR3 RMSD across AF3 runs.")
    parser.add_argument("--csvs", nargs="+", required=True, metavar="NAME=PATH",
                        help="One or more run_name=/path/to/rmsd.csv pairs.")
    parser.add_argument("--plot-out", default="compare_grid.png",
                        help="Output path for the grid plot (default: compare_grid.png).")
    parser.add_argument("--csv-out", default="compare_winners.csv",
                        help="Output path for the winners CSV (default: compare_winners.csv).")
    args = parser.parse_args()

    run_specs = parse_csv_args(args.csvs)
    run_data = {}  # run_name -> {pdb_id -> {ptm, cdr3_ca_rmsd}}
    for name, path in run_specs.items():
        run_data[name] = load_csv(path)
        print(f"Loaded {len(run_data[name])} entries from {name} ({path})")

    run_names = list(run_specs.keys())

    # Collect all pdb_ids that appear in at least one run
    all_pdb_ids = sorted(set().union(*(d.keys() for d in run_data.values())))
    print(f"\n{len(all_pdb_ids)} unique nanobodies across all runs")

    # ── 1. Grid plot ──────────────────────────────────────────────
    n = len(all_pdb_ids)
    ncols = min(6, n)
    nrows = math.ceil(n / ncols)

    fig, axes = plt.subplots(nrows, ncols, figsize=(3.2 * ncols, 2.8 * nrows), squeeze=False)
    fig.suptitle("pTM vs CDR3 Cα RMSD by run", fontsize=14, y=1.01)

    x_positions = np.arange(len(run_names))
    colors = {"ptm": "#2196F3", "cdr3_ca_rmsd": "#E53935"}

    for idx, pdb_id in enumerate(all_pdb_ids):
        ax = axes[idx // ncols][idx % ncols]
        ptm_vals = []
        rmsd_vals = []
        for rn in run_names:
            entry = run_data[rn].get(pdb_id)
            ptm_vals.append(entry["ptm"] if entry else math.nan)
            rmsd_vals.append(entry["cdr3_ca_rmsd"] if entry else math.nan)

        ax.set_title(pdb_id, fontsize=9, fontweight="bold")

        # pTM on left y-axis
        ax.set_ylabel("pTM", color=colors["ptm"], fontsize=7)
        ax.bar(x_positions - 0.15, ptm_vals, width=0.3, color=colors["ptm"], alpha=0.8, label="pTM")
        ax.set_ylim(0, 1.05)
        ax.tick_params(axis="y", labelcolor=colors["ptm"], labelsize=6)

        # RMSD on right y-axis
        ax2 = ax.twinx()
        ax2.set_ylabel("CDR3 RMSD (Å)", color=colors["cdr3_ca_rmsd"], fontsize=7)
        ax2.bar(x_positions + 0.15, rmsd_vals, width=0.3, color=colors["cdr3_ca_rmsd"], alpha=0.8, label="CDR3 RMSD")
        ax2.tick_params(axis="y", labelcolor=colors["cdr3_ca_rmsd"], labelsize=6)

        ax.set_xticks(x_positions)
        ax.set_xticklabels(run_names, rotation=45, ha="right", fontsize=6)

    # Hide unused subplots
    for idx in range(n, nrows * ncols):
        axes[idx // ncols][idx % ncols].set_visible(False)

    # Shared legend
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor=colors["ptm"], alpha=0.8, label="pTM"),
                       Patch(facecolor=colors["cdr3_ca_rmsd"], alpha=0.8, label="CDR3 Cα RMSD")]
    fig.legend(handles=legend_elements, loc="upper right", fontsize=9)

    plt.tight_layout()
    fig.savefig(args.plot_out, dpi=150, bbox_inches="tight")
    print(f"\nPlot saved to {args.plot_out}")

    # ── 2. Winners CSV ────────────────────────────────────────────
    fieldnames = ["pdb_id", "best_ptm_run", "best_ptm_value",
                  "best_rmsd_run", "best_rmsd_value", "runs_present"]
    rows_out = []

    for pdb_id in all_pdb_ids:
        best_ptm_run, best_ptm_val = None, -1.0
        best_rmsd_run, best_rmsd_val = None, float("inf")
        present = []

        for rn in run_names:
            entry = run_data[rn].get(pdb_id)
            if entry is None:
                continue
            present.append(rn)
            ptm = entry["ptm"]
            rmsd_val = entry["cdr3_ca_rmsd"]
            if not math.isnan(ptm) and ptm > best_ptm_val:
                best_ptm_val = ptm
                best_ptm_run = rn
            if not math.isnan(rmsd_val) and rmsd_val < best_rmsd_val:
                best_rmsd_val = rmsd_val
                best_rmsd_run = rn

        rows_out.append({
            "pdb_id": pdb_id,
            "best_ptm_run": best_ptm_run or "",
            "best_ptm_value": f"{best_ptm_val:.4f}" if best_ptm_run else "",
            "best_rmsd_run": best_rmsd_run or "",
            "best_rmsd_value": f"{best_rmsd_val:.4f}" if best_rmsd_run else "",
            "runs_present": ";".join(present),
        })

    out_path = Path(args.csv_out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    # Print summary
    from collections import Counter
    ptm_wins = Counter(r["best_ptm_run"] for r in rows_out if r["best_ptm_run"])
    rmsd_wins = Counter(r["best_rmsd_run"] for r in rows_out if r["best_rmsd_run"])

    print(f"\nWinners CSV saved to {out_path}")
    print(f"\npTM wins:  {dict(ptm_wins)}")
    print(f"RMSD wins: {dict(rmsd_wins)}")


if __name__ == "__main__":
    main()
