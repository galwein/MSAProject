#!/bin/bash
# 04_inject_msa.sh <TARGET>
#
# Stage 4: Assemble the custom-MSA job JSON.
#   - Takes the base job JSON (stage 1)
#   - Injects hits.a3m as unpairedMsa (stage 2 output)
#   - Copies the templates field from the baseline _data.json (stage 3 output)
#   - Patches pairedMsa="" / templates=[] if missing (AF3 requires all three)
#
# Runs on cinder, no SLURM (pure Python, seconds).
#
# Inputs:
#   inference_runs/<TARGET>/job_base/<TARGET>/<TARGET>.json
#   results/msa_default_1984csv/<TARGET>/hits.a3m
#   inference_runs/<TARGET>/baseline_af3/<TARGET>/<TARGET>_data.json
# Output:
#   inference_runs/<TARGET>/job_with_msa/<TARGET>/<TARGET>.json

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_lib.sh
source "$SCRIPT_DIR/_lib.sh"

if [ $# -ne 1 ]; then
    echo "Usage: $0 <TARGET>"
    exit 1
fi
TARGET="$1"

ensure_at_project_root
require_file "$(job_base_json "$TARGET")"    "Run 01_prepare_target.sh first."
require_file "$(msa_a3m "$TARGET")"          "Run 02_run_msa.sh and wait for the SLURM job to finish."
require_file "$(baseline_data_json "$TARGET")" "Run 03_run_baseline_af3.sh and wait for the SLURM job to finish."

# shellcheck disable=SC1091
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate "$AF3_CONDA_ENV"

OUT_JOB_DIR="$(job_with_msa_dir "$TARGET")/$TARGET"
mkdir -p "$OUT_JOB_DIR"
OUT_JSON="$(job_with_msa_json "$TARGET")"

print_header "Stage 4 — Inject MSA + templates"
echo "  base JSON      : $(job_base_json "$TARGET")"
echo "  A3M            : $(msa_a3m "$TARGET")"
echo "  templates from : $(baseline_data_json "$TARGET")"
echo "  output JSON    : $OUT_JSON"
echo

python3 scripts/msa_builder/inject_msa_to_af3_json.py \
    --json           "$(job_base_json "$TARGET")" \
    --a3m            "$(msa_a3m "$TARGET")" \
    --templates-from "$(baseline_data_json "$TARGET")" \
    --output         "$OUT_JSON"

# Safety net: ensure pairedMsa and templates fields exist on every protein
# entry (AF3 raises if any of unpairedMsa/pairedMsa/templates are missing).
python3 scripts/msa_builder/patch_missing_msa_fields.py "$(job_with_msa_dir "$TARGET")"

require_file "$OUT_JSON" "inject_msa_to_af3_json.py did not produce the expected output."

echo ""
echo "DONE. Next step:"
echo "    bash scripts/inference/05_run_custom_msa_af3.sh $TARGET"
