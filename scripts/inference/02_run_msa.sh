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

if [ $# -ne 1 ]; then
    echo "Usage: $0 <TARGET>"
    exit 1
fi
TARGET="$1"

ensure_at_project_root
require_file "$(cdrs_tsv "$TARGET")" \
    "Run 01_prepare_target.sh first to create the CDR manifest."

# run_msa_pipeline.sh paths in column 5 of cdrs.tsv are relative to the
# project root — that's what we sbatch from, so they resolve correctly.
CDRS_REL="${PROJECT_ROOT}/inference_runs/${TARGET}/cdrs.tsv"

print_header "Stage 2 — MMseqs2 + mafft (cinder, SLURM)"
JOB_NAME="msa_${TARGET}"
EXPECTED_OUT="$(msa_a3m "$TARGET")"

echo "Submitting MSA job:"
echo "  target  : $TARGET"
echo "  mode    : $SEARCH_MODE"
echo "  DB      : $DB_SUFFIX"
echo "  output  : $EXPECTED_OUT"
echo

set -x
sbatch --job-name="$JOB_NAME" \
    scripts/cdr_search/run_msa_pipeline.sh \
    "$TARGET" "$CDRS_REL" "$SEARCH_MODE" "$DB_SUFFIX"
{ set +x; } 2>/dev/null

cat <<EOF

Submitted. Monitor with:
    squeue -u \$USER
    sacct -u \$USER --starttime=\$(date +%F) --format=JobID,JobName%30,State,Elapsed -n

When the job finishes, verify:
    ls -la $EXPECTED_OUT
    grep -c '^>' $EXPECTED_OUT   # number of hits + query

Next step (after the MSA job is DONE):
    bash scripts/inference/03_run_baseline_af3.sh $TARGET
EOF
