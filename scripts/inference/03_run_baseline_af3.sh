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

usage() {
    cat >&2 <<EOF
Usage:
  $0 <TARGET>
  $0 --from-file <targets.tsv>      # uses column 1 only
EOF
    exit 1
}

if [ $# -lt 1 ]; then usage; fi
if [ "$1" = "--from-file" ]; then
    [ $# -ne 2 ] && usage
else
    [ $# -ne 1 ] && usage
fi
parse_iteration_args "$@"
ensure_at_project_root

for line in "${ITER_LINES[@]}"; do
    TARGET=$(printf '%s\n' "$line" | awk '{print $1}')
    [ -z "$TARGET" ] && { echo "ERROR: empty target id in row '$line'" >&2; exit 1; }

    require_file "$(job_base_json "$TARGET")" \
        "Run 01_prepare_target.sh first to create the base job JSON for $TARGET."

    INPUT_DIR="$(job_base_dir "$TARGET")/$TARGET"
    OUTPUT_DIR="$(baseline_af3_dir "$TARGET")"
    mkdir -p "$OUTPUT_DIR"

    print_header "Stage 3 — Baseline AF3 (phoenix, GPU, SLURM) :: $TARGET"
    echo "  input : $INPUT_DIR"
    echo "  output: $OUTPUT_DIR"

    # submit_af3_jobs.sh discovers each *.json under -i and sbatches one
    # GPU job per JSON. Single-target here -> one sbatch.
    bash scripts/af_runners/submit_af3_jobs.sh \
        -i "$INPUT_DIR" \
        -o "$OUTPUT_DIR"
done

cat <<EOF

Submitted ${#ITER_LINES[@]} target(s). Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

Expected wall-clock: ~1–3 h per target.

When all jobs are DONE, verify baseline _data.json for each target,
then run stage 4:
EOF
if [ "${#ITER_LINES[@]}" -eq 1 ]; then
    T=$(printf '%s\n' "${ITER_LINES[0]}" | awk '{print $1}')
    echo "    bash scripts/inference/04_inject_msa.sh $T"
else
    echo "    bash scripts/inference/04_inject_msa.sh --from-file <targets.tsv>"
fi
