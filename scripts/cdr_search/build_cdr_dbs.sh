#!/bin/bash
#SBATCH --job-name=build_cdr_dbs
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --time=4:00:00
#SBATCH --output=mmseqs_cdr_db/slurm_%j.out
#SBATCH --error=mmseqs_cdr_db/slurm_%j.err
#SBATCH --constraint=avx2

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
CSV_FILES="data/oas_unpaired_camels/*.csv"

echo "=============================="
echo "Building CDR1 DB"
echo "=============================="
python3 $SCRIPT create-db $CSV_FILES \
    --output-db mmseqs_cdr_db/cdr1_db \
    --cdr-type cdr1 \
    --temp-dir mmseqs_cdr_db/cdr1_tmp
cp mmseqs_cdr_db/cdr1_tmp/seq_id_mapping.json mmseqs_cdr_db/cdr1_mapping.json
echo "CDR1 mapping saved to: mmseqs_cdr_db/cdr1_mapping.json"

echo "=============================="
echo "Building CDR2 DB"
echo "=============================="
python3 $SCRIPT create-db $CSV_FILES \
    --output-db mmseqs_cdr_db/cdr2_db \
    --cdr-type cdr2 \
    --temp-dir mmseqs_cdr_db/cdr2_tmp
cp mmseqs_cdr_db/cdr2_tmp/seq_id_mapping.json mmseqs_cdr_db/cdr2_mapping.json
echo "CDR2 mapping saved to: mmseqs_cdr_db/cdr2_mapping.json"

echo "=============================="
echo "All DBs built."
echo "=============================="
