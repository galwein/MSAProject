#!/bin/bash
# 03_run_baseline_af3.sh <TARGET>
#
# Stage 3: Baseline AF3 run (no custom MSA). This serves TWO purposes:
#   (a) produces <TARGET>_data.json with the templates field — needed by stage 4
#       to inject AF3-discovered templates into our custom-MSA job
#   (b) gives a baseline structure to compare against in stage 6
#
# IMPORTANT: must be run on phoenix (GPU). The wrapper uses ssh to submit if
# you're on cinder; if you're already on phoenix, drop the ssh part.
#
# Input:  inference_runs/<TARGET>/job_base/<TARGET>/<TARGET>.json
# Output: inference_runs/<TARGET>/baseline_af3/<TARGET>/<TARGET>_data.json (+ structure)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_lib.sh
source "$SCRIPT_DIR/_lib.sh"

if [ $# -ne 1 ]; then
    echo "Usage: $0 <TARGET>"
    exit 1
fi
TARGET="$1"

ensure_at_project_root
require_file "$(job_base_json "$TARGET")" \
    "Run 01_prepare_target.sh first to create the base job JSON."

INPUT_DIR="$(job_base_dir "$TARGET")/$TARGET"
OUTPUT_DIR="$(baseline_af3_dir "$TARGET")"
mkdir -p "$OUTPUT_DIR"

print_header "Stage 3 — Baseline AF3 (phoenix, GPU, SLURM)"
echo "  input : $INPUT_DIR"
echo "  output: $OUTPUT_DIR"
echo

# run_af_gpu_on_all_jobs.sh discovers each *.json under -i and sbatches one
# GPU job per JSON. Single-target here -> one sbatch.
set -x
bash scripts/af_runners/run_af_gpu_on_all_jobs.sh \
    -i "$INPUT_DIR" \
    -o "$OUTPUT_DIR"
{ set +x; } 2>/dev/null

cat <<EOF

Submitted. Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

Expected wall-clock: ~1–3 h depending on chain length and GPU type.

When DONE, verify:
    ls -la $(baseline_data_json "$TARGET")

Next step (after the baseline AF3 job is DONE):
    bash scripts/inference/04_inject_msa.sh $TARGET
EOF
