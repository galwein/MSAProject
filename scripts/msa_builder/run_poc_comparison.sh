#!/bin/bash
#SBATCH --job-name=poc_db_comparison
#SBATCH --mem=16G
#SBATCH --cpus-per-task=4
#SBATCH --time=2:00:00
#SBATCH --output=poc/slurm_%j.out
#SBATCH --error=poc/slurm_%j.err
#SBATCH --constraint=avx2

umask 003

# Activate conda env
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate /cs/labs/dina/galwein/rmsd_env_py39

# Select the right mmseqs binary for this node's CPU
MMSEQS_BIN=$(which mmseqs)
if ! $MMSEQS_BIN version &>/dev/null; then
    # AVX2 binary failed — try SSE4.1 fallback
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

SCRIPT="scripts/msa_builder/poc_db_comparison.py"
CDR3_DB="mmseqs_cdr_db/cdr3_db_all"
CDR3_MAP="mmseqs_cdr_db/seq_id_mapping.json"
FULL_DB="poc/fullseq_db"
FULL_MAP="poc/fullseq_mapping.json"
QUERY="ARAGEGRSWYPGYYYGMDY"
COMMON="--cdr3-db $CDR3_DB --cdr3-mapping $CDR3_MAP --full-seq-db $FULL_DB --full-seq-mapping $FULL_MAP --cdr3-query $QUERY --cov-mode 2 --evalue 100 --sensitivity 7.5"

echo "=============================="
echo "Run 2: coverage 0.5"
echo "=============================="
python3 $SCRIPT $COMMON --coverage 0.5 --workdir poc/run2_cov2_c0.5/

echo "=============================="
echo "Run 3: coverage 0.5 + identity 0.3"
echo "=============================="
python3 $SCRIPT $COMMON --coverage 0.5 --identity 0.3 --workdir poc/run3_cov2_c0.5_id0.3/

echo "=============================="
echo "Run 4: coverage 0.8"
echo "=============================="
python3 $SCRIPT $COMMON --coverage 0.8 --workdir poc/run4_cov2_c0.8/

echo "=============================="
echo "All runs complete."
echo "=============================="
