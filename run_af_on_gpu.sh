#!/bin/csh

#SBATCH --mem=20G
#SBATCH --time=48:00:00
#SBATCH --exclude=creek-01,creek-02,firth-02,firth-01,hasufel-01,khan-02
#SBATCH --killable
#SBATCH --requeue
#SBATCH --gres=gg:g4,vmem:20g

setenv PATH $PATH':/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/bin'
source "/sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.csh"
conda activate '/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3-conda'

python /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/alphafold3/run_alphafold.py --jackhmmer_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/jackhmmer --db_dir $3 --model_dir /cs/usr/bshor/sci/installations/af3_variations/deepmind/models --hmmbuild_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmbuild --hmmsearch_binary_path /cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/hmmer/bin/hmmsearch --input_dir $1 --output_dir $2 --force_output_dir


