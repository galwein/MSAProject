#!/bin/bash
# Submit AF3 inference for merged MSA jobs (one sbatch per target)
# Usage: bash submit_merged_msa_inference.sh
#
# Naming: inference_merged_msa_v1 = AF3 default MSA + CDR k5 MSA merged

INPUT_BASE="/cs/labs/dina/lotemtzur/MSAproject/data/benchAbsGray/af3_jobs_subset36_merged_msa"
OUTPUT_BASE="/cs/labs/dina/lotemtzur/MSAproject/results/inference_merged_msa_v1"
DB_DIR="/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/databases"
MODEL_DIR="/cs/usr/bshor/sci/installations/af3_variations/deepmind/models"
AF3_SCRIPT="/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3/run_alphafold.py"
CONDA_SH="/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh"
CONDA_ENV="/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3-conda"

mkdir -p "$OUTPUT_BASE"

for target_dir in "$INPUT_BASE"/*/; do
    target=$(basename "$target_dir")
    echo "Submitting: $target"

    sbatch --job-name="af3m_${target}" \
           --mem=20G \
           --time=72:00:00 \
           --gres=gg:g4:1 \
           --exclude=creek-01,creek-02 \
           --output="${OUTPUT_BASE}/slurm_${target}_%j.out" \
           --error="${OUTPUT_BASE}/slurm_${target}_%j.err" \
           --wrap="#!/bin/bash
export PATH=/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/bin:\$PATH
. $CONDA_SH
conda activate $CONDA_ENV
python $AF3_SCRIPT \
  --jackhmmer_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/jackhmmer \
  --hmmbuild_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmbuild \
  --hmmsearch_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmsearch \
  --db_dir $DB_DIR \
  --model_dir $MODEL_DIR \
  --input_dir ${INPUT_BASE}/${target} \
  --output_dir ${OUTPUT_BASE}/${target}
"
done

echo "All jobs submitted."
