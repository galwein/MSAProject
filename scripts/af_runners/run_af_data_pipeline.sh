#!/bin/csh

#SBATCH --mem=20G
#SBATCH --time=24:00:00
#SBATCH --constraint=avx2
#SBATCH -c 4

# AF3 Data Pipeline ONLY (CPU, no inference)
# Usage: sbatch run_af_data_pipeline.sh <input_dir> <output_dir> <db_dir>

setenv PATH $PATH':/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/bin'
source "/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.csh"
conda activate '/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3-conda'

python /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3/run_alphafold.py --jackhmmer_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/jackhmmer --hmmbuild_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmbuild --hmmsearch_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmsearch --db_dir $3 --model_dir /cs/usr/bshor/sci/installations/af3_variations/deepmind/models --input_dir $1 --output_dir $2 --norun_inference --force_output_dir
