#!/bin/bash
# inject_all_msa.sh
#
# For all nanobodies with non-empty A3M files, inject the MSA into
# a copy of the AF3 job JSON for MSA-enriched prediction runs.
#
# Usage:
#   bash scripts/msa_builder/inject_all_msa.sh \
#       --msa-dir results/msa \
#       --jobs-dir nanobody_baseline/benchfold/af_jobs \
#       --output-dir nanobody_msa_injected/benchfold/af_jobs

set -euo pipefail

MSA_DIR="results/msa"
JOBS_DIR="results/baselines/nanobody_baseline/benchfold/af_jobs"
OUTPUT_DIR="results/sa_injected/benchfold/af_jobs"
BASELINE_DIR=""   # If set, copy templates from baseline data JSONs
MIN_SEQS=1         # Minimum MSA sequences to include a target

while [[ $# -gt 0 ]]; do
    case "$1" in
        --msa-dir)      MSA_DIR="$2";      shift 2 ;;
        --jobs-dir)     JOBS_DIR="$2";     shift 2 ;;
        --output-dir)   OUTPUT_DIR="$2";   shift 2 ;;
        --baseline-dir) BASELINE_DIR="$2"; shift 2 ;;
        --min-seqs)     MIN_SEQS="$2";     shift 2 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

echo "MSA dir:      $MSA_DIR"
echo "Jobs dir:     $JOBS_DIR"
echo "Output dir:   $OUTPUT_DIR"
echo "Baseline dir: ${BASELINE_DIR:-<none>}"
echo "Min seqs:     $MIN_SEQS"
echo ""

injected=0
skipped=0
failed=0

for a3m_file in "$MSA_DIR"/*/hits.a3m; do
    # Skip A3M files below minimum sequence threshold
    n_seqs=$(grep -c "^>" "$a3m_file" 2>/dev/null || echo 0)
    if [ "$n_seqs" -le "$MIN_SEQS" ]; then
        continue
    fi

    # Extract PDB ID from path: results/msa/<PDB>/hits.a3m
    PDB=$(basename "$(dirname "$a3m_file")")
    pdb_lower=$(echo "$PDB" | tr '[:upper:]' '[:lower:]')

    # Find matching job folder (case-insensitive)
    JOB_DIR=$(find "$JOBS_DIR" -maxdepth 1 -type d -iname "job_${pdb_lower}_*" 2>/dev/null | head -1)
    if [ -z "$JOB_DIR" ]; then
        # Fallback: broader match
        JOB_DIR=$(find "$JOBS_DIR" -maxdepth 1 -type d -iname "*${pdb_lower}*" 2>/dev/null | head -1)
    fi

    if [ -z "$JOB_DIR" ]; then
        echo "SKIP: $PDB — no matching job folder found in $JOBS_DIR"
        skipped=$((skipped + 1))
        continue
    fi

    # Find the JSON file inside the job folder
    JSON_FILE=$(find "$JOB_DIR" -maxdepth 1 -name "*.json" -type f | head -1)
    if [ -z "$JSON_FILE" ]; then
        echo "SKIP: $PDB — no JSON file in $JOB_DIR"
        skipped=$((skipped + 1))
        continue
    fi

    # Create output path mirroring job folder structure
    OUT_JOB_DIR="$OUTPUT_DIR/$(basename "$JOB_DIR")"
    mkdir -p "$OUT_JOB_DIR"
    OUT_JSON="$OUT_JOB_DIR/$(basename "$JSON_FILE")"

    # Find baseline data JSON for templates (if --baseline-dir set)
    TEMPLATES_ARG=""
    if [ -n "$BASELINE_DIR" ]; then
        BL_JOB=$(find "$BASELINE_DIR" -maxdepth 1 -type d -iname "job_${pdb_lower}_*" 2>/dev/null | head -1)
        if [ -n "$BL_JOB" ]; then
            BL_JSON=$(find "$BL_JOB" -maxdepth 1 -name "*_data.json" -type f 2>/dev/null | head -1)
            if [ -n "$BL_JSON" ]; then
                TEMPLATES_ARG="--templates-from $BL_JSON"
            fi
        fi
    fi

    # Inject MSA
    if python3 scripts/msa_builder/inject_msa_to_af3_json.py \
        --json "$JSON_FILE" \
        --a3m "$a3m_file" \
        $TEMPLATES_ARG \
        --output "$OUT_JSON" 2>&1; then
        echo "  ✓ $PDB: injected ($n_seqs seqs) → $(basename "$OUT_JOB_DIR")"
        injected=$((injected + 1))
    else
        echo "  ✗ $PDB: injection failed"
        failed=$((failed + 1))
    fi
done

echo ""
echo "Done. Injected: $injected, Skipped: $skipped, Failed: $failed"
echo "Output: $OUTPUT_DIR"
