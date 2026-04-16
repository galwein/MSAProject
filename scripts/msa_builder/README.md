# msa_builder — CDR3-Driven MSA Pipeline

Builds custom MSAs for AlphaFold3 jobs using CDR3-similarity-based retrieval from an OAS/AIRR database.

## Pipeline overview

```
OAS CSV files
    └─ mmseqs_cdr_search.py create-db  →  cdr1/2/3_db  (done once)

queries/*.fasta
    └─ process_fasta_folder.sh         →  jobs_tier0/   (Tier-0 baseline, no MSA)

cdrs.tsv  +  cdr1/2/3_db
    └─ run_msa_pipeline.sh (SLURM)     →  results/msa/*/hits.a3m

results/msa/  +  jobs_tier0/
    └─ inject_all_msa.sh               →  jobs_tier1/   (MSA-injected, Tier-1)
```

The scripts in this folder implement the MSA construction layer. They can be used individually (for a single job) or via `inject_all_msa.sh` (for a whole jobs folder).

---

## Scripts

### 1. `matches_to_fasta.py`

Converts `matches.csv` (output of `mmseqs_cdr_search.py search`) into a FASTA of full-length variable-region AA sequences.

Full-chain sequence is reconstructed by concatenating per-region AIRR columns:
`fwr1_aa + cdr1_aa + fwr2_aa + cdr2_aa + fwr3_aa + cdr3_aa + fwr4_aa`

The query sequence is **always prepended as the first record** — required by `build_a3m.py`.

```bash
python3 matches_to_fasta.py \
    --matches matches.csv \
    --query-seq EVQLVESGGG... \
    --query-id myNanobody_A \
    --output hits.fasta

# Or supply query from a FASTA file (first record is used)
python3 matches_to_fasta.py \
    --matches matches.csv \
    --query-fasta query.fasta \
    --output hits.fasta \
    --max-hits 500
```

| Argument | Description |
|---|---|
| `--matches` | `matches.csv` from `mmseqs_cdr_search.py search` |
| `--query-seq` | Query AA sequence (inline string) |
| `--query-fasta` | Query FASTA file (first record used) — mutually exclusive with `--query-seq` |
| `--query-id` | Header label for the query record (default: `query`) |
| `--max-hits` | Cap number of hit sequences (after deduplication) |
| `--output` | Output FASTA path |

---

### 2. `build_a3m.py`

Aligns the FASTA from step 1 with `mafft --keeplength` and converts the result to A3M format.

- The **first sequence** in the input FASTA is the query (reference row).  
- `--keeplength` ensures the query has no gap characters, which is required by AF3's `unpairedMsa` field.
- Insertion columns (relative to the query) are written lowercase in hit rows; deletion columns are written as `-`.

```bash
python3 build_a3m.py \
    --input hits.fasta \
    --output hits.a3m \
    --threads 8
```

| Argument | Description |
|---|---|
| `--input` | FASTA file (query first) |
| `--output` | Output A3M file path |
| `--threads` | Threads for mafft (default: 4) |

**Requires:** `mafft` on PATH. Install via `conda install -c bioconda mafft` or `brew install mafft`.

---

### 3. `inject_msa_to_af3_json.py`

Injects a prebuilt A3M into an AF3 job JSON as the `unpairedMsa` field for a specific protein chain.

```bash
# Inject into chain A, write new file
python3 inject_msa_to_af3_json.py \
    --json job.json \
    --a3m hits.a3m \
    --chain-id A \
    --output job_with_msa.json

# Inject into first protein chain, overwrite in place
python3 inject_msa_to_af3_json.py \
    --json job.json \
    --a3m hits.a3m \
    --in-place

# Also inject pairedMsa (for multimer runs)
python3 inject_msa_to_af3_json.py \
    --json job.json \
    --a3m unpaired.a3m \
    --paired-msa paired.a3m \
    --chain-id A \
    --output job_msa.json
```

| Argument | Description |
|---|---|
| `--json` | Input AF3 job JSON |
| `--a3m` | A3M file to inject as `unpairedMsa` |
| `--chain-id` | Protein chain to inject into (default: first chain) |
| `--output` | Write updated JSON to this path |
| `--in-place` | Overwrite input JSON (mutually exclusive with `--output`) |
| `--paired-msa` | Optional A3M for `pairedMsa` field |

---

### 4. `inject_all_msa.sh`

Batch injection wrapper. Loops over pre-built `hits.a3m` files and injects each into the matching AF3 job JSON.

This script is the final step after the SLURM-based MSA pipeline (`run_msa_pipeline.sh`) has produced A3M files in `results/msa/*/`.

```bash
bash inject_all_msa.sh \
    --msa-dir results/msa \
    --jobs-dir data/benchAbsGray/af3_jobs_nb_alone \
    --output-dir results/msa_injected/af3_jobs_nb_alone
```

| Argument | Description |
|---|---|
| `--msa-dir` | Directory containing per-nanobody subdirs with `hits.a3m` |
| `--jobs-dir` | Tier-0 job folder (each subfolder has one `*.json`) |
| `--output-dir` | Output folder for MSA-injected job copies |

The script:
- Skips A3M files with ≤1 sequence (query-only, no hits)
- Matches MSA folder names to job folders by PDB ID (case-insensitive)
- Injects the A3M as `unpairedMsa` on the first protein chain
- Reports injected / skipped / failed counts

---

## End-to-end example

```bash
# 0. (Already done) Build CDR1/2/3 databases from OAS CSV files
sbatch scripts/cdr_search/build_cdr_dbs.sh

# 1. Generate Tier-0 jobs (no MSA baseline)
bash scripts/af_job_generators/process_fasta_folder.sh \
    -i queries/ \
    -o jobs_tier0/

# 2. Run MSA pipeline for all nanobodies (SLURM)
MANIFEST=data/benchAbsGray/cdrs.tsv
for id in $(tail -n +2 "$MANIFEST" | cut -f1); do
    sbatch --job-name="$id" scripts/cdr_search/run_msa_pipeline.sh "$id" "$MANIFEST"
done

# 3. Inject pre-built MSAs into Tier-0 jobs
bash scripts/msa_builder/inject_all_msa.sh \
    --msa-dir results/msa \
    --jobs-dir jobs_tier0/ \
    --output-dir jobs_tier1/
```

The resulting `jobs_tier1/` folder has the same structure as `jobs_tier0/` and can be passed directly to the AF3 runners.

---

## Single-job example

```bash
# CDR3 search
python3 scripts/cdr_search/mmseqs_cdr_search.py search \
    --db mmseqs_cdr_db/cdr3_db_all \
    --mapping mmseqs_cdr_db/seq_id_mapping.json \
    --cdr3 "ATTPRGSWYPWSPYDYW" \
    --output workdir/matches.csv

# Convert to FASTA
python3 scripts/msa_builder/matches_to_fasta.py \
    --matches workdir/matches.csv \
    --query-seq EVQLVESGGG... \
    --query-id myNanobody_A \
    --output workdir/hits.fasta

# Build A3M
python3 scripts/msa_builder/build_a3m.py \
    --input workdir/hits.fasta \
    --output workdir/hits.a3m

# Inject into AF3 JSON
python3 scripts/msa_builder/inject_msa_to_af3_json.py \
    --json jobs_tier0/my_job/my_job.json \
    --a3m workdir/hits.a3m \
    --chain-id A \
    --output jobs_tier1/my_job/my_job.json
```
