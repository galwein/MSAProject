#!/bin/bash
#SBATCH --job-name=batch_rmsd
#SBATCH --output=logs/batch_rmsd_%j.out
#SBATCH --error=logs/batch_rmsd_%j.err
#SBATCH --time=01:00:00
#SBATCH --mem=8G
#SBATCH --cpus-per-task=1

# Usage:
#   sbatch --job-name=rmsd_baseline scripts/analysis/run_batch_rmsd.sh baseline
#   sbatch --job-name=rmsd_msa     scripts/analysis/run_batch_rmsd.sh msa

set -euo pipefail

PROJECT=/cs/labs/dina/lotemtzur/MSAproject
PYTHON=/cs/labs/dina/galwein/rmsd_env_py39/bin/python3
SCRIPT=${PROJECT}/scripts/analysis/batch_rmsd.py

XTAL_BOUND=${PROJECT}/data/benchAbsGray/Xtal/nanobody/bound
XTAL_UNBOUND=${PROJECT}/data/benchAbsGray/Xtal/nanobody/unbound

RUN_TYPE=${1:?Usage: $0 <baseline|msa>}

mkdir -p ${PROJECT}/logs ${PROJECT}/results/rmsd

case "${RUN_TYPE}" in
  baseline)
    AF_DIR=${PROJECT}/results/inference_subset36
    OUTPUT=${PROJECT}/results/rmsd/rmsd_baseline.csv
    ;;
  msa)
    AF_DIR=${PROJECT}/results/inference_msa_1984csv
    OUTPUT=${PROJECT}/results/rmsd/rmsd_msa_1984csv.csv
    ;;
  *)
    echo "ERROR: Unknown run type '${RUN_TYPE}'. Use 'baseline' or 'msa'."
    exit 1
    ;;
esac

echo "=== Batch RMSD: ${RUN_TYPE} ==="
echo "AF dir:  ${AF_DIR}"
echo "Xtal:    ${XTAL_BOUND} + ${XTAL_UNBOUND}"
echo "Output:  ${OUTPUT}"
echo ""

${PYTHON} ${SCRIPT} \
    --af-dir "${AF_DIR}" \
    --xtal-dir "${XTAL_BOUND}" "${XTAL_UNBOUND}" \
    --output "${OUTPUT}" \
    --true-chain H \
    --af-chain A \
    --scheme imgt

echo ""
echo "=== Done ==="
