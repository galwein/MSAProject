#!/bin/bash
# 05_run_custom_msa_af3.sh <TARGET>
#
# Stage 5: AF3 inference with the custom CDR-MSA injected. Runs on phoenix (GPU).
#
# Input:  inference_runs/<TARGET>/job_with_msa/<TARGET>/<TARGET>.json
# Output: inference_runs/<TARGET>/custom_msa_af3/<TARGET>/   (predicted CIF + scores)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_lib.sh
source "$SCRIPT_DIR/_lib.sh"

if [ $# -ne 1 ]; then
    echo "Usage: $0 <TARGET>"
    exit 1
fi
TARGET="$1"

ensure_at_project_root
require_file "$(job_with_msa_json "$TARGET")" \
    "Run 04_inject_msa.sh first."

INPUT_DIR="$(job_with_msa_dir "$TARGET")/$TARGET"
OUTPUT_DIR="$(custom_af3_dir "$TARGET")"
mkdir -p "$OUTPUT_DIR"

print_header "Stage 5 — Custom-MSA AF3 (phoenix, GPU, SLURM)"
echo "  input : $INPUT_DIR"
echo "  output: $OUTPUT_DIR"
echo

set -x
bash scripts/af_runners/run_af_gpu_on_all_jobs.sh \
    -i "$INPUT_DIR" \
    -o "$OUTPUT_DIR"
{ set +x; } 2>/dev/null

cat <<EOF

Submitted. Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

Expected wall-clock: ~1–3 h.

When DONE, verify:
    ls -la $OUTPUT_DIR/$TARGET/

Next step (OPTIONAL, only if you have a crystal):
    bash scripts/inference/06_compare.sh $TARGET <renum_${TARGET}.pdb>
EOF
