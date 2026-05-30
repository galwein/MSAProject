#!/bin/bash
# 06_compare.sh <TARGET> <crystal_pdb>
#
# OPTIONAL stage: per-CDR Cα RMSD vs a crystal structure.
# Only useful if you have a reference PDB. Runs on cinder, no SLURM (seconds).
#
# Computes RMSD for:
#   - the baseline AF3 prediction (stage 3 output)
#   - the custom-MSA AF3 prediction (stage 5 output)
# against the same crystal so you can read the gain side-by-side.
#
# Inputs:
#   <TARGET>        identifier used in all prior stages
#   <crystal_pdb>   path to renum_<TARGET>.pdb (or any chain-H PDB)
# Outputs:
#   inference_runs/<TARGET>/rmsd/baseline.txt
#   inference_runs/<TARGET>/rmsd/custom_msa.txt
#   inference_runs/<TARGET>/rmsd/summary.txt

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_lib.sh
source "$SCRIPT_DIR/_lib.sh"

if [ $# -ne 2 ]; then
    echo "Usage: $0 <TARGET> <crystal_pdb>"
    exit 1
fi
TARGET="$1"
CRYSTAL="$2"

ensure_at_project_root
require_file "$CRYSTAL" "Provide a crystal PDB with chain H."

# shellcheck disable=SC1091
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate "$AF3_CONDA_ENV"

mkdir -p "$(rmsd_dir "$TARGET")"

# AF3 predicted CIF lives at <output>/<job_name>/<job_name>_model.cif
BASELINE_CIF="$(baseline_af3_dir "$TARGET")/$TARGET/${TARGET}_model.cif"
CUSTOM_CIF="$(custom_af3_dir   "$TARGET")/$TARGET/${TARGET}_model.cif"

require_file "$BASELINE_CIF" "Baseline AF3 prediction not found — re-run 03_run_baseline_af3.sh."
require_file "$CUSTOM_CIF"   "Custom-MSA AF3 prediction not found — re-run 05_run_custom_msa_af3.sh."

print_header "Stage 6 — RMSD vs crystal"
echo "  crystal       : $CRYSTAL"
echo "  baseline pred : $BASELINE_CIF"
echo "  custom pred   : $CUSTOM_CIF"
echo

# get_af_cdrs_rmsd.py prints per-region RMSDs to stdout.
# Predicted CIFs from AF3 always have chain id 'A' for the first chain;
# the renum_*.pdb crystals have chain id 'H' (per project convention).
{
    echo "# baseline (no custom MSA)"
    python3 scripts/analysis/get_af_cdrs_rmsd.py "$CRYSTAL" H "$BASELINE_CIF" A imgt
} | tee "$(rmsd_dir "$TARGET")/baseline.txt"

{
    echo "# custom MSA"
    python3 scripts/analysis/get_af_cdrs_rmsd.py "$CRYSTAL" H "$CUSTOM_CIF" A imgt
} | tee "$(rmsd_dir "$TARGET")/custom_msa.txt"

{
    echo "=== Summary for $TARGET ==="
    echo "--- baseline ---";   cat "$(rmsd_dir "$TARGET")/baseline.txt"
    echo "--- custom MSA ---"; cat "$(rmsd_dir "$TARGET")/custom_msa.txt"
} > "$(rmsd_dir "$TARGET")/summary.txt"

echo ""
echo "DONE. Summary: $(rmsd_dir "$TARGET")/summary.txt"
