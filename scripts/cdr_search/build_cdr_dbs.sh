#!/bin/bash
#SBATCH --job-name=build_cdr_dbs
#SBATCH --mem=16G
#SBATCH --cpus-per-task=4
#SBATCH --time=24:00:00
#SBATCH --output=mmseqs_cdr_db/slurm_%j.out
#SBATCH --error=mmseqs_cdr_db/slurm_%j.err
#SBATCH --constraint=avx2

# Usage:
#   sbatch build_cdr_dbs.sh <cdr_type> <db_name> [csv_files...]
#   sbatch build_cdr_dbs.sh all <db_name> [csv_files...]    # submits 3 parallel jobs
#
# Examples:
#   sbatch build_cdr_dbs.sh cdr3 1984csv data/oas_unpaired_camels/*.csv data/oas/every_10_download/*.csv
#   sbatch build_cdr_dbs.sh all expanded data/oas/every_10_download/*.csv

CDR_TYPE="${1:?Usage: $0 <cdr1|cdr2|cdr3|all> <db_name> [csv_files...]}"
DB_NAME="${2:?Usage: $0 <cdr1|cdr2|cdr3|all> <db_name> [csv_files...]}"
shift 2

# If "all", sbatch this script once per CDR type and exit
if [ "$CDR_TYPE" = "all" ]; then
    SELF="$(readlink -f "$0")"
    for cdr in cdr1 cdr2 cdr3; do
        sbatch "$SELF" "$cdr" "$DB_NAME" "$@"
    done
    exit 0
fi

umask 003

# Activate conda env
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate /cs/labs/dina/galwein/rmsd_env_py39

# Select the right mmseqs binary for this node's CPU
MMSEQS_BIN=$(which mmseqs)
if ! $MMSEQS_BIN version &>/dev/null; then
    CONDA_BIN=$(dirname $MMSEQS_BIN)
    for candidate in mmseqs_sse41 mmseqs_sse2; do
        if [ -x "$CONDA_BIN/$candidate" ] && $CONDA_BIN/$candidate version &>/dev/null; then
            MMSEQS_BIN="$CONDA_BIN/$candidate"
            echo "Using fallback MMseqs2 binary: $MMSEQS_BIN"
            break
        fi
    done
fi
echo "MMseqs2 binary: $MMSEQS_BIN  ($(hostname))"
export MMSEQS="$MMSEQS_BIN"

SCRIPT="scripts/cdr_search/mmseqs_cdr_search.py"

# Accept CSV files as remaining arguments, default to original camels dir
if [ $# -gt 0 ]; then
    CSV_FILES=("$@")
else
    CSV_FILES=(data/oas_unpaired_camels/*.csv)
fi
N_CSV=${#CSV_FILES[@]}
echo "CSV sources: ${N_CSV} files"

DB_PATH="${CDR_TYPE}_db_${DB_NAME}"
echo "=============================="
echo "Building ${CDR_TYPE^^} DB → mmseqs_cdr_db/${DB_PATH}"
echo "=============================="
python3 $SCRIPT create-db "${CSV_FILES[@]}" \
    --output-db "mmseqs_cdr_db/${DB_PATH}" \
    --cdr-type "$CDR_TYPE" \
    --temp-dir "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_tmp"
# Copy mapping (supports both .json legacy and .jsonl streaming format)
if [ -f "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_tmp/seq_id_mapping.jsonl" ]; then
    cp "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_tmp/seq_id_mapping.jsonl" "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_mapping.jsonl"
    echo "${CDR_TYPE^^} mapping saved to: mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_mapping.jsonl"
elif [ -f "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_tmp/seq_id_mapping.json" ]; then
    cp "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_tmp/seq_id_mapping.json" "mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_mapping.json"
    echo "${CDR_TYPE^^} mapping saved to: mmseqs_cdr_db/${CDR_TYPE}_${DB_NAME}_mapping.json"
fi

echo "=============================="
echo "Done."
echo "=============================="
