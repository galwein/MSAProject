#!/bin/bash
# 02_run_msa.sh <TARGET>
#
# Stage 2: CDR-based MMseqs2 search + mafft → hits.a3m.
# Submits ONE SLURM job to cinder (CPU). Submit-and-return; user monitors with squeue/sacct.
#
# Defaults baked in (override by calling run_msa_pipeline.sh directly):
#   search mode  = default   (MMseqs2 k=6, s=7.5 — production)
#   DB suffix    = 1984csv   (130M-entry OAS camel DB)
#
# Input:  inference_runs/<TARGET>/cdrs.tsv         (produced by 01_prepare_target.sh)
# Output: results/msa_default_1984csv/<TARGET>/hits.a3m  (after the SLURM job finishes)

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

SUBMITTED_JOBS=()
EXPECTED_OUTS=()
for line in "${ITER_LINES[@]}"; do
    TARGET=$(printf '%s\n' "$line" | awk '{print $1}')
    [ -z "$TARGET" ] && { echo "ERROR: empty target id in row '$line'" >&2; exit 1; }

    require_file "$(cdrs_tsv "$TARGET")" \
        "Run 01_prepare_target.sh first to create the CDR manifest for $TARGET."

    # run_msa_pipeline.sh paths in column 5 of cdrs.tsv are relative to the
    # project root — that's what we sbatch from, so they resolve correctly.
    CDRS_REL="${PROJECT_ROOT}/inference_runs/${TARGET}/cdrs.tsv"

    print_header "Stage 2 — MMseqs2 + mafft (cinder, SLURM) :: $TARGET"
    JOB_NAME="msa_${TARGET}"
    EXPECTED_OUT="$(msa_a3m "$TARGET")"
    echo "  target  : $TARGET"
    echo "  mode    : $SEARCH_MODE"
    echo "  DB      : $DB_SUFFIX"
    echo "  DB dir  : $DB_DIR"
    echo "  output  : $EXPECTED_OUT"

    SBATCH_OUT=$(sbatch --parsable --job-name="$JOB_NAME" \
        scripts/cdr_search/run_msa_pipeline.sh \
        "$TARGET" "$CDRS_REL" "$SEARCH_MODE" "$DB_SUFFIX" "$DB_DIR")
    echo "  JobID   : $SBATCH_OUT"
    SUBMITTED_JOBS+=("$SBATCH_OUT $TARGET")
    EXPECTED_OUTS+=("$EXPECTED_OUT")
done

cat <<EOF

Submitted ${#SUBMITTED_JOBS[@]} job(s). Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

Submitted JobIDs:
EOF
printf '    %s\n' "${SUBMITTED_JOBS[@]}"

cat <<EOF

When all jobs are DONE, verify A3M outputs:
EOF
printf '    ls -la %s\n' "${EXPECTED_OUTS[@]}"

if [ "${#ITER_LINES[@]}" -eq 1 ]; then
    echo
    echo "Next step (after the job is DONE):"
    echo "    bash scripts/inference/03_run_baseline_af3.sh $(printf '%s\n' "${ITER_LINES[0]}" | awk '{print $1}')"
else
    echo
    echo "Next step (after all jobs are DONE):"
    echo "    bash scripts/inference/03_run_baseline_af3.sh --from-file <targets.tsv>"
fi
