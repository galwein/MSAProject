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

    require_file "$(job_with_msa_json "$TARGET")" \
        "Run 04_inject_msa.sh first for $TARGET."

    INPUT_DIR="$(job_with_msa_dir "$TARGET")/$TARGET"
    OUTPUT_DIR="$(custom_af3_dir "$TARGET")"
    mkdir -p "$OUTPUT_DIR"

    print_header "Stage 5 — Custom-MSA AF3 (phoenix, GPU, SLURM) :: $TARGET"
    echo "  input : $INPUT_DIR"
    echo "  output: $OUTPUT_DIR"

    bash scripts/af_runners/submit_af3_jobs.sh \
        -i "$INPUT_DIR" \
        -o "$OUTPUT_DIR"
done

cat <<EOF

Submitted ${#ITER_LINES[@]} target(s). Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

Expected wall-clock: ~1–3 h per target.

When all jobs are DONE, find each predicted CIF at
    inference_runs/<TARGET>/custom_msa_af3/<TARGET>/<TARGET>_model.cif

OPTIONAL next step (per-target, only if you have crystals):
    bash scripts/inference/06_compare.sh <TARGET> <crystal.pdb>
    bash scripts/inference/06_compare.sh --from-file <targets.tsv>  # needs col 3 = crystal
EOF
