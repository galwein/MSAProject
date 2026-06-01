#!/bin/bash
# 01_prepare_target.sh <TARGET> <vh_fasta>
#
# Stage 1 of the inference pipeline. Runs on cinder, no SLURM (fast, local).
#
#   - Copies the input VH FASTA into inference_runs/<TARGET>/inputs/<TARGET>.fasta
#   - Extracts CDR1/2/3 with AbNumber (IMGT scheme) → cdrs.tsv (1-row manifest)
#   - Generates the base AF3 job JSON (no MSA, no templates) under job_base/
#
# Input:
#   <TARGET>     short identifier you'll use throughout the pipeline (e.g. demoNb_01)
#   <vh_fasta>   path to a single-record VH FASTA (one chain, deposited sequence)
#
# Outputs created under inference_runs/<TARGET>/:
#   inputs/<TARGET>.fasta
#   vh/<TARGET>.fasta            (canonical VH FASTA written by extract_cdrs_from_fasta)
#   cdrs.tsv                     (one data row; consumed by 02_run_msa.sh)
#   job_base/<TARGET>/<TARGET>.json

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=_lib.sh
source "$SCRIPT_DIR/_lib.sh"

if [ $# -ne 2 ]; then
    echo "Usage: $0 <TARGET> <vh_fasta>"
    exit 1
fi
TARGET="$1"
SRC_FASTA="$2"

require_file "$SRC_FASTA" "Provide a VH FASTA (single record, one chain)."
ensure_at_project_root

# --- 0. activate env (AbNumber lives in rmsd_env_py39) ---------------------
# shellcheck disable=SC1091
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate "$AF3_CONDA_ENV"

# --- 1. layout + copy input ------------------------------------------------
print_header "[1/3] Layout + copy input FASTA"
mkdir -p "$(inputs_dir "$TARGET")" "$(vh_dir "$TARGET")" "$(job_base_dir "$TARGET")"
DEST_FASTA="$(inputs_dir "$TARGET")/${TARGET}.fasta"
cp -f "$SRC_FASTA" "$DEST_FASTA"
echo "Copied:  $DEST_FASTA"

# --- 2. extract CDRs and write 1-row cdrs.tsv ------------------------------
print_header "[2/3] Extract CDR1/2/3 (AbNumber, IMGT)"
# extract_cdrs_from_fasta.py reads ALL fastas in --fastas-dir; we point it at a
# directory that contains only this one renamed file so the manifest has a
# stable single row keyed by <TARGET>.
TMP_FASTAS_DIR="$(target_root "$TARGET")/_extract_input"
rm -rf "$TMP_FASTAS_DIR" && mkdir -p "$TMP_FASTAS_DIR"
cp -f "$DEST_FASTA" "$TMP_FASTAS_DIR/${TARGET}.fasta"

python3 scripts/preprocess/extract_cdrs_from_fasta.py \
    --fastas-dir  "$TMP_FASTAS_DIR" \
    --output-dir  "$(vh_dir "$TARGET")" \
    --output-tsv  "$(cdrs_tsv "$TARGET")"

rm -rf "$TMP_FASTAS_DIR"

# Sanity: confirm CDR3 is non-empty (otherwise the MSA stage will skip CDR3 search)
ROW=$(grep -P "^${TARGET}\t" "$(cdrs_tsv "$TARGET")" || true)
if [ -z "$ROW" ]; then
    echo "ERROR: $TARGET not in $(cdrs_tsv "$TARGET") — AbNumber likely failed." >&2
    exit 1
fi
CDR3=$(echo "$ROW" | cut -f4)
if [ -z "$CDR3" ]; then
    echo "WARNING: CDR3 is empty for $TARGET. AbNumber may have failed on this sequence."
    echo "         The MSA stage will skip CDR3 search and try CDR1/CDR2,"
    echo "         but those are usually too short to produce hits either."
fi
echo "Manifest: $(cdrs_tsv "$TARGET")"
column -t -s $'\t' "$(cdrs_tsv "$TARGET")"

# --- 3. generate base AF3 job JSON ----------------------------------------
print_header "[3/3] Generate base AF3 job JSON"
# --job_name $TARGET → deterministic path (no timestamp suffix).
python3 scripts/af_job_generators/job_generator_from_fasta.py \
    "$DEST_FASTA" \
    "$(job_base_dir "$TARGET")" \
    --job_name "$TARGET"

require_file "$(job_base_json "$TARGET")" \
    "job_generator_from_fasta.py was expected to create this file."

echo ""
echo "DONE. Next step:"
echo "    bash scripts/inference/02_run_msa.sh $TARGET"
