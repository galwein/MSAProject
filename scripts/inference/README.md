# Inference Pipeline — User Guide

Run the custom CDR-MSA + AlphaFold3 pipeline on the HUJI cluster for a
**new nanobody** (or any VH chain). All heavy artifacts (130M-entry OAS
camel CDR DBs, AF3 weights) are already on the cluster — do not rebuild them.

> **Shortcut path:** if you just want to predict one nanobody with the
> production defaults, skip this guide and use the wrappers documented in
> [`WRAPPERS.md`](WRAPPERS.md). Six commands, zero parameter choices.
>
> This guide is the **primary reference** for anyone who needs to change a
> parameter, swap a DB, or run only part of the pipeline.

---

## 0. Setup (once)

- SSH access to **cinder** (CPU jobs + prep) and **phoenix** (GPU jobs).
- Project root on the cluster: `/cs/labs/dina/lotemtzur/MSAproject`. Run
  every command below from there.
- Activate the env when running Python helpers directly:
  ```bash
  source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
  conda activate /cs/labs/dina/galwein/rmsd_env_py39
  ```
- (Optional but recommended) populate the navigation symlinks once:
  ```bash
  bash scripts/inference/setup_links.sh
  ls scripts/inference/_links/
  # → preprocess  cdr_search  msa_builder  af_job_generators  af_runners
  #   analysis  mmseqs_cdr_db  results
  ```
  Then `scripts/inference/_links/cdr_search/` etc. point straight at the real
  scripts; no `cd` gymnastics required.

---

## Pipeline overview

```
VH FASTA
   │
   ├─► preprocess/extract_cdrs_from_fasta.py   (CDR1/2/3 → manifest)
   │      → cdrs.tsv
   │
   └─► af_job_generators/job_generator_from_fasta.py   (base AF3 job JSON)
          → job_base/<TARGET>/<TARGET>.json

cdrs.tsv  +  prebuilt mmseqs_cdr_db/cdr3_db_1984csv
   │  cdr_search/run_msa_pipeline.sh   (cinder, SLURM)
   ▼
results/msa_<mode>_<DB>/<TARGET>/hits.a3m

job_base/<TARGET>/<TARGET>.json
   │  af_runners/submit_af3_jobs.sh   (phoenix, SLURM)
   ▼
baseline_af3/<TARGET>/<TARGET>_data.json   (templates for stage 4)
baseline_af3/<TARGET>/<TARGET>_model.cif   (baseline prediction)

hits.a3m + baseline _data.json
   │  msa_builder/inject_msa_to_af3_json.py --templates-from …
   │  msa_builder/patch_missing_msa_fields.py
   ▼
job_with_msa/<TARGET>/<TARGET>.json
   │  af_runners/submit_af3_jobs.sh   (phoenix, SLURM)
   ▼
custom_msa_af3/<TARGET>/<TARGET>_model.cif   (custom-MSA prediction)

(optional) analysis/get_af_cdrs_rmsd.py — per-CDR RMSD vs crystal
```

Five mandatory stages + one optional analysis stage. Stages 3 → 4 → 5 are
strictly serial (4 needs 3's `_data.json`; 5 needs 4's job JSON). Within a
stage, multiple targets can run in parallel — just submit one SLURM job per
target.

---

## Stage 1 — Extract CDRs and build the base AF3 job JSON

Both steps are local, run on cinder, no SLURM.

> **Batch mode.** Every stage wrapper accepts a `--from-file <targets.tsv>`
> flag instead of a single `<TARGET>`. See [Running many targets](#running-many-targets)
> for the file format. The single-target form below works exactly the same;
> the batch form just iterates it.

### 1a · `scripts/preprocess/extract_cdrs_from_fasta.py`

Extracts CDR1/CDR2/CDR3 (IMGT scheme, via AbNumber) from a VH sequence and
writes them to a manifest TSV that downstream stages read. For multi-chain
input FASTAs it also picks the VH chain by reference to a chain mapping.

```bash
# Put your FASTA(s) in any folder; the script reads ALL *.fasta in --fastas-dir.
python3 scripts/preprocess/extract_cdrs_from_fasta.py \
    --fastas-dir  /path/to/my_fastas/ \
    --output-dir  inference_runs/<TARGET>/vh/ \
    --output-tsv  inference_runs/<TARGET>/cdrs.tsv
```

| Flag | Meaning |
|---|---|
| `--fastas-dir` | Directory of `.fasta`/`.fa` files (one or more records per file). Subfolders are ignored. |
| `--output-tsv` | **The real output.** One row per input file: `pdb_id, cdr1, cdr2, cdr3, vh_fasta, has_light_chain`. |
| `--output-dir` | Per-input VH FASTA (single-record, single-line). The path of this file ends up in the TSV's `vh_fasta` column and is opened by the MSA pipeline as the query record — so this dir is required, not optional. For single-record input it's a normalised copy; for multi-chain input only the heavy chain is kept. |
| `--chain-csv`  | *Optional, legacy.* Maps `pdb_id → heavy-chain letter` for multi-chain FASTAs from pdb2fasta. Skip for single-record inputs (default chain letter `H` is used if needed). |

Common variations:
- **One target at a time:** create a one-file folder before invoking. The
  wrapper `01_prepare_target.sh` does exactly this.
- **AbNumber fails / CDR3 empty:** the input isn't a clean VH (truncated,
  non-Ig, signal peptide attached). Fix the FASTA before retrying.

### 1b · `scripts/af_job_generators/job_generator_from_fasta.py`

Produces the AF3 job JSON (no MSA, no templates yet).

```bash
python3 scripts/af_job_generators/job_generator_from_fasta.py \
    inference_runs/<TARGET>/vh/<TARGET>.fasta \
    inference_runs/<TARGET>/job_base/ \
    --job_name <TARGET>          # deterministic dir name; omit for timestamped
```

| Flag | Meaning |
|---|---|
| positional `fasta_file` | FASTA to convert. Each record becomes a separate chain in one job. |
| positional `output_dir` | Job folder is created at `<output_dir>/<job_name>/<job_name>.json`. |
| `--job_name` | Override the default `job_<fasta_basename>_<timestamp>` (recommended for reproducible paths). |
| `--model_seeds` | One or more ints. AF3 runs N independent samples. Default `1`. Try `--model_seeds 1 2 3` for 3 seeds. |
| `--exclude_ids` / `--include-only` | Drop or keep specific chain letters from the FASTA. |

---

## Stage 2 — CDR-based MSA (`scripts/cdr_search/run_msa_pipeline.sh`)

SLURM job on **cinder** (CPU, ~30 min – 2 h). Calls
`mmseqs_cdr_search.py multi-search` then `matches_to_fasta.py` then
`build_a3m.py` end-to-end.

```bash
sbatch --job-name=msa_<TARGET> \
    scripts/cdr_search/run_msa_pipeline.sh \
    <TARGET> <CDR_MANIFEST> <SEARCH_MODE> <DB_SUFFIX>
```

| Positional arg | Production default | Meaning |
|---|---|---|
| `<TARGET>` | (required) | Must match a value in column 1 (`pdb_id`) of `<CDR_MANIFEST>`. The wrapper looks up that row to read the CDR sequences and the VH FASTA path. Output goes to `results/msa_<MODE>_<DB>/<TARGET>/`. |
| `<CDR_MANIFEST>` | `data/benchAbsGray/cdrs.tsv` | TSV from stage 1a. Columns: `pdb_id, cdr1, cdr2, cdr3, vh_fasta, has_light_chain`. |
| `<SEARCH_MODE>` | `default` | `default` = MMseqs2 auto k (=6) at `-s 7.5`. `k5` = `-k 5` (fewer seeds, more recall on short CDR3s). `exhaustive` = full Smith-Waterman (slow, max recall). |
| `<DB_SUFFIX>` | `1984csv` | DB-set name. Inside `<DB_DIR>` the script reads `cdr{1,2,3}_db_<SUFFIX>` + `cdr{1,2,3}_<SUFFIX>_mapping.{json,jsonl}`. Omit for the legacy unsuffixed DBs. |
| `<DB_DIR>` | `mmseqs_cdr_db` | Directory holding the CDR DB-set. Override to point at DBs stored elsewhere on disk; the naming convention inside still applies. |

Output: `results/msa_<MODE>_<DB>/<TARGET>/hits.a3m` (+ `matches.csv`, `hits.fasta`).

Behind the scenes the wrapper passes these MMseqs2 flags to
`mmseqs_cdr_search.py multi-search` (override by calling the underlying
script directly — see below):

```
--sensitivity 7.5    # 1–7.5; higher = slower, more sensitive
--coverage    0.0    # cov-mode 2: aligned/query_len; 0.0 keeps everything
--evalue      100000 # scaled for 130M DB; lower to be stricter
--max-seqs    10000  # cap per CDR before merging
```

### Customise the search directly

If you need to change the e-value, k-mer length, identity threshold, or
search only one CDR, skip the SLURM wrapper and call the Python tool:

```bash
python3 scripts/cdr_search/mmseqs_cdr_search.py multi-search \
    --cdr3         ARAGEGRSWYPGYYYGMDY \
    --cdr3-db      mmseqs_cdr_db/cdr3_db_1984csv \
    --cdr3-mapping mmseqs_cdr_db/cdr3_1984csv_mapping.jsonl \
    --output       my_run/matches.csv \
    --sensitivity 7.5 --coverage 0.0 --evalue 100 --max-seqs 5000 \
    --temp-dir    my_run/tmp
```

Then run `matches_to_fasta.py` + `build_a3m.py` manually (see stage 4
docstrings or `scripts/msa_builder/README.md`).

| Search-tool flag | When to change it |
|---|---|
| `--cdr1` / `--cdr2` / `--cdr3` | At least one required. Combine to widen recall. |
| `--cdr1-db` / `--cdr1-mapping` (etc.) | Point at a different prebuilt DB. |
| `--evalue` | See **E-value scaling** below. Lower (e.g. `100`) for stricter hits; default `100000` is calibrated for the 130M DB. |
| `--max-seqs` | Cap hits per CDR. Raise for rare CDR3s, lower to limit MSA size. |
| `--sensitivity` | Drop to 4–6 if you want faster runs and don't need max recall. |
| `-k / --kmer-length` | `0` = auto. Set `5` for short CDR3s to widen prefilter. |
| `--exhaustive-search` | Full Smith-Waterman; ignore k-mer prefilter. Slow but exhaustive. |
| `--coverage` | See **Coverage filter** below. `0.0`–`1.0` fraction interpreted by the current `--cov-mode`. The wrapper uses `0.0` (no filter). |

### E-value scaling

MMseqs2 e-value (like BLAST) is roughly

```
E ≈ K · m · n · exp(-λ · S)
```

where `m` is the query length, `n` is **the total residue count of the
database**, `S` is the alignment score, and `K`, `λ` are Karlin-Altschul
constants for the substitution matrix. The takeaway: **`E` scales linearly
with database size**. A hit at `--evalue 100` against a 1.4M-sequence DB is
equivalent in significance to a hit at `--evalue ≈ 9300` against the
130M-sequence DB.

That's why the production default is `--evalue 100000`: it was originally
`100` on the small DB and was raised ~1000× to preserve the same recall
when we moved to the 130M DB. If you switch to a smaller DB and want the
same strictness, **scale `--evalue` down proportionally** to the residue
count ratio.

### Coverage filter (`--cov-mode` and `--coverage`)

`--coverage c` is the threshold; `--cov-mode` decides **what `c` is a
fraction of**:

| `--cov-mode` | Formula | Use when |
|---|---|---|
| `0` (default in raw MMseqs2) | `min(aln/m, aln/n) ≥ c` (both sides) | Both query and target should be mostly covered. |
| `1` | `aln/n ≥ c` (target coverage) | The DB target should be mostly covered by the alignment. |
| **`2` (what this pipeline uses)** | `aln/m ≥ c` (query coverage) | The **query** should be mostly covered. Correct for "short CDR vs long VH" — anything else makes the search return ~0 hits because a 15-aa CDR can't cover a 120-aa VH. |
| `3` | `aln/max(m,n) ≥ c` | Coverage relative to the longer of the two. |
| `4` | `aln/min(m,n) ≥ c` | Coverage relative to the shorter. |
| `5` | `aln/(short seq incl. extensions) ≥ c` | Special: extensions allowed. |

`c` runs `0.0`–`1.0`:

- `0.0` — **no coverage filter** (the wrapper default). Keeps every hit
  that survives the e-value cutoff.
- `0.5` — at least half of the query (CDR) must align to the DB sequence.
  In practice drops only ~1% of hits vs `0.0`, because MMseqs2 already
  requires a meaningful alignment to assign an e-value.
- `0.8` — strict; useful if you want only hits where almost the entire
  CDR aligned. Drops more of the partial / mismatched-length hits.
- `1.0` — exact-length alignment of the full query only. Very strict; use
  only when you specifically want full-CDR matches.

**Impact:** raising `--coverage` increases specificity (fewer false hits,
shallower MSA) and decreases recall. Lowering it does the opposite.

### Inspect / cap the resulting MSA

```bash
grep -c '^>' results/msa_default_1984csv/<TARGET>/hits.a3m   # query + hits
head -2     results/msa_default_1984csv/<TARGET>/hits.a3m   # confirm query is first row
```

A healthy CDR3 search produces hundreds to thousands of hits. **1 hit
(query only) typically means:**

- **CDR3 short for the k-mer prefilter.** MMseqs2 at default `k=6` reads
  the query as overlapping 6-mers; a query of length `n` produces
  `n − k + 1` k-mers. So CDR3 = 8 aa → only 3 seeds; CDR3 = 10 aa → 5
  seeds. Below ~10 aa the prefilter loses statistical power and the
  search returns ~0 hits regardless of e-value. The wrapper actively
  skips the CDR3 search when CDR3 < 8 aa (see `run_msa_pipeline.sh`),
  because at that point the prefilter is noise.
- **The same problem makes CDR1/CDR2 unhelpful in practice.** CDR1/CDR2
  are typically 5–7 aa long — below or right at the k=6 threshold — so
  even when the wrapper "falls back" to CDR1/CDR2 searches, they
  contribute few or zero hits. In practice CDR3 is the only viable
  search target; the CDR1/CDR2 fallback rarely rescues the MSA.
- **E-value too strict.** Lower `--evalue` than the production default
  (`100000`) shrinks the hit list. See **E-value scaling** above.

For short-CDR3 targets, the most effective remediations are:

| Try | What it does |
|---|---|
| `<SEARCH_MODE>=k5` (or call the tool with `-k 5`) | Smaller k-mer = more seeds per query; widens the prefilter. Reasonable rescue for CDR3 ≈ 7–10 aa. |
| `<SEARCH_MODE>=exhaustive` | Skips k-mer prefilter entirely (full Smith-Waterman). Slow but guaranteed to find anything statistically significant. |
| Raise `--max-seqs` and/or `--evalue` | Only helps when the prefilter found *something* — won't conjure hits from nothing. |

---

## Stage 3 — Baseline AF3 (`scripts/af_runners/submit_af3_jobs.sh`)

SLURM job on **phoenix** (GPU, ~1 – 3 h). Runs vanilla AF3 — no custom MSA.

**Why this stage exists** (two reasons, both required by the pipeline):

1. **Template extraction.** AF3 requires the `templates` field whenever a
   custom MSA is supplied (stage 5). AF3's data pipeline runs a
   template-hit search and writes the results into `<TARGET>_data.json`.
   Stage 4 copies that `templates` field into the custom-MSA job JSON, so
   stage 5 uses AF3-discovered templates rather than re-running the
   template search.
2. **Reference prediction.** The `<TARGET>_model.cif` produced here is the
   "AF3 with default MSA" baseline. Stage 6 RMSDs the custom-MSA prediction
   against the crystal *and* against this baseline, so you can see whether
   the custom MSA actually improved the model.

```bash
bash scripts/af_runners/submit_af3_jobs.sh \
    -i inference_runs/<TARGET>/job_base/<TARGET>/ \
    -o inference_runs/<TARGET>/baseline_af3/
```

| Flag | Meaning |
|---|---|
| `-i` | Folder of job folders. The script `find`s every `*.json` under it and `sbatch`s one GPU job per JSON. |
| `-o` | Output root. Each job writes `<job_name>/{<job_name>_model.cif,_data.json,ranking_scores.csv,...}`. |
| `-d` | AF3 DB dir. Default `/cs/usr/bshor/.../databases` — almost never override. |
| `-s` | AF3 GPU sbatch script. Default `run_af_on_gpu.sh` at repo root; override to use `run_af_inference_only.sh` or `run_af_data_pipeline.sh`. |
| `--dry-run` | Print the sbatch commands without submitting. |

GPU-side flags (constraints, vmem, walltime) live in
`run_af_on_gpu.sh` / `run_af_inference_only.sh` SBATCH headers — edit
those if you need a different GPU class or longer walltime.

Verify when COMPLETED — both outputs are needed downstream:

```bash
ls inference_runs/<TARGET>/baseline_af3/<TARGET>/<TARGET>_data.json   # → templates for stage 4
ls inference_runs/<TARGET>/baseline_af3/<TARGET>/<TARGET>_model.cif   # → baseline for stage 6
```

---

## Stage 4 — Inject MSA + templates

Two short Python calls, both local on cinder (no SLURM):

```bash
# 4a · inject the A3M and copy the templates from the baseline _data.json
python3 scripts/msa_builder/inject_msa_to_af3_json.py \
    --json           inference_runs/<TARGET>/job_base/<TARGET>/<TARGET>.json \
    --a3m            results/msa_default_1984csv/<TARGET>/hits.a3m \
    --templates-from inference_runs/<TARGET>/baseline_af3/<TARGET>/<TARGET>_data.json \
    --output         inference_runs/<TARGET>/job_with_msa/<TARGET>/<TARGET>.json

# 4b · safety net: ensure pairedMsa="" and templates=[] exist on every chain
python3 scripts/msa_builder/patch_missing_msa_fields.py \
    inference_runs/<TARGET>/job_with_msa/
```

Why both calls: AF3 imposes a hard validation rule — whenever **any**
custom MSA is supplied on a chain, that chain must carry **all three**
fields (`unpairedMsa`, `pairedMsa`, `templates`). Missing any of them
makes AF3 raise before inference starts.

- **4a** (`inject_msa_to_af3_json.py`) writes `unpairedMsa` from the A3M
  and, if `--templates-from` is given, copies `templates` from the
  baseline `_data.json`. It does **not** set `pairedMsa` unless you also
  pass `--paired-msa` or `--copy-paired-msa`.
- **4b** (`patch_missing_msa_fields.py`) walks every `*.json` under the
  given dir; for each protein chain that has `unpairedMsa`, it back-fills
  `pairedMsa=""` and `templates=[]` if they're missing. **Idempotent and
  never overwrites existing values** — running it on an already-correct
  JSON is a no-op. Always safe to run as a final step.

| `inject_msa_to_af3_json.py` flag | Meaning |
|---|---|
| `--json` | Base job JSON from stage 1b. |
| `--a3m` | A3M from stage 2 (must start with the same sequence as the job). |
| `--chain-id` | Which protein chain to inject into. Default: first protein. |
| `--templates-from` | Baseline `_data.json` whose `templates` field to copy. Skip for "no templates". |
| `--copy-paired-msa` | Also copy `pairedMsa` from `--templates-from`. Useful only for multimer runs. |
| `--paired-msa` | Inject a separate `pairedMsa` A3M. Multimer-only. |
| `--in-place` | Overwrite `--json`. Mutually exclusive with `--output`. |

| `patch_missing_msa_fields.py` flag | Meaning |
|---|---|
| positional `jobs_dir` | Root dir; the script walks subfolders for `*.json`. |
| `--dry-run` | Report what would change, don't write. |

---

## Stage 5 — Custom-MSA AF3 inference

Same script as stage 3, different input/output dirs:

```bash
bash scripts/af_runners/submit_af3_jobs.sh \
    -i inference_runs/<TARGET>/job_with_msa/<TARGET>/ \
    -o inference_runs/<TARGET>/custom_msa_af3/
```

This is "the answer": `inference_runs/<TARGET>/custom_msa_af3/<TARGET>/<TARGET>_model.cif`.

---

## Stage 6 (optional) — RMSD vs crystal

Only useful if you already have a reference structure.

```bash
python3 scripts/analysis/get_af_cdrs_rmsd.py \
    <crystal.pdb> H \
    inference_runs/<TARGET>/custom_msa_af3/<TARGET>/<TARGET>_model.cif A \
    imgt
```

Positionals: `<true_pdb> <true_heavy_chain> <af_cif> <af_heavy_chain> [scheme]`.
The renum_*.pdb crystals in this repo use chain `H`; AF3 predictions use
chain `A` (or whatever you passed in stage 1b).

For a side-by-side baseline-vs-custom comparison, also run it against
`baseline_af3/<TARGET>/<TARGET>_model.cif` and diff the per-CDR numbers.
For dataset-wide comparison plots, see `scripts/analysis/compare_runs.py`.

---

## Running many targets

Every wrapper accepts `--from-file <targets.tsv>` instead of a single
`<TARGET>`. The targets file is one row per target, with optional columns:

```
# target_id           fasta_path                              crystal_pdb (optional, stage 6)
7ox1_sanity           data/sabdab_test/vh_fastas/7ox1_0.fasta data/.../renum_7ox1_0.pdb
demo_02               /path/to/demo_02.fasta
demo_03               /path/to/demo_03.fasta                  /path/to/renum_demo_03.pdb
```

- Lines starting with `#` and blank lines are ignored.
- **Column 1** = `target_id` — used by every stage.
- **Column 2** = `fasta_path` — required by stage 1 (1a/1b); ignored by stages 2–5.
- **Column 3** = `crystal_pdb` — required by stage 6 only; rows with empty
  col 3 are silently skipped by stage 6.

See [`targets.tsv.example`](targets.tsv.example) for a working starter file.

Run each stage exactly once across the whole set:

```bash
# stage 1 — local, processes every row sequentially
bash scripts/inference/01_prepare_target.sh        --from-file targets.tsv

# stage 2 — submits one SLURM job per row, returns immediately
bash scripts/inference/02_run_msa.sh               --from-file targets.tsv

# wait until all stage-2 jobs are COMPLETED (squeue), then on phoenix:
bash scripts/inference/03_run_baseline_af3.sh      --from-file targets.tsv

# wait, then back on cinder:
bash scripts/inference/04_inject_msa.sh            --from-file targets.tsv

# then on phoenix:
bash scripts/inference/05_run_custom_msa_af3.sh    --from-file targets.tsv

# optional, on cinder:
bash scripts/inference/06_compare.sh               --from-file targets.tsv
```

In batch mode, **stages 2 / 3 / 5 submit one SLURM job per row** (they print
the JobIDs as they go). Stages 1, 4 and 6 iterate the same file locally
in a single process. The strict serial dependency 3 → 4 → 5 still holds:
wait for **all** stage-N jobs to finish before launching stage N+1.

---

## Prebuilt artifacts — do NOT rebuild

| Path | What | Why not to rebuild |
|---|---|---|
| `mmseqs_cdr_db/cdr{1,2,3}_db_1984csv*` | 130M-entry OAS camel CDR DBs | Rebuilds take ~24 h and require all source CSVs in `data/oas_unpaired_camels/`. |
| `mmseqs_cdr_db/cdr3_db_all*` | Legacy 1.4M DB | Kept for back-compat. |
| `/cs/usr/bshor/.../localalphafold3/databases/` | AF3 sequence + template DBs | Maintained centrally. |
| `/cs/usr/bshor/.../models/` | AF3 weights | Maintained centrally. |

If you genuinely need to rebuild a CDR DB (new OAS dump, different organism),
see `scripts/cdr_search/build_cdr_dbs.sh` — but talk to the maintainer first.

---

## End-to-end manual example (no wrappers)

Useful as a template if you want to change two or three params:

```bash
TARGET=demoNb_01
ROOT=/cs/labs/dina/lotemtzur/MSAproject
cd $ROOT

source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate /cs/labs/dina/galwein/rmsd_env_py39

# --- Stage 1 ---
mkdir -p inference_runs/$TARGET/{inputs,vh,job_base}
cp /path/to/$TARGET.fasta  inference_runs/$TARGET/inputs/$TARGET.fasta
mkdir -p inference_runs/$TARGET/_in && cp inference_runs/$TARGET/inputs/$TARGET.fasta inference_runs/$TARGET/_in/

python3 scripts/preprocess/extract_cdrs_from_fasta.py \
    --fastas-dir inference_runs/$TARGET/_in \
    --output-dir inference_runs/$TARGET/vh \
    --output-tsv inference_runs/$TARGET/cdrs.tsv

python3 scripts/af_job_generators/job_generator_from_fasta.py \
    inference_runs/$TARGET/inputs/$TARGET.fasta \
    inference_runs/$TARGET/job_base/ \
    --job_name $TARGET

# --- Stage 2 (cinder, SLURM) ---
sbatch --job-name=msa_$TARGET \
    scripts/cdr_search/run_msa_pipeline.sh \
    $TARGET $ROOT/inference_runs/$TARGET/cdrs.tsv default 1984csv

# wait for COMPLETED, then ssh to phoenix:

# --- Stage 3 (phoenix, SLURM) ---
bash scripts/af_runners/submit_af3_jobs.sh \
    -i inference_runs/$TARGET/job_base/$TARGET/ \
    -o inference_runs/$TARGET/baseline_af3/

# wait for COMPLETED, then back on cinder:

# --- Stage 4 ---
python3 scripts/msa_builder/inject_msa_to_af3_json.py \
    --json           inference_runs/$TARGET/job_base/$TARGET/$TARGET.json \
    --a3m            results/msa_default_1984csv/$TARGET/hits.a3m \
    --templates-from inference_runs/$TARGET/baseline_af3/$TARGET/${TARGET}_data.json \
    --output         inference_runs/$TARGET/job_with_msa/$TARGET/$TARGET.json
python3 scripts/msa_builder/patch_missing_msa_fields.py \
    inference_runs/$TARGET/job_with_msa/

# --- Stage 5 (phoenix, SLURM) ---
bash scripts/af_runners/submit_af3_jobs.sh \
    -i inference_runs/$TARGET/job_with_msa/$TARGET/ \
    -o inference_runs/$TARGET/custom_msa_af3/
```

---

## See also

- [`WRAPPERS.md`](WRAPPERS.md) — the shortcut path (six bash wrappers, no
  parameter choices).
- `scripts/cdr_search/README.md` — deeper notes on MMseqs2 search & DB build.
- `scripts/msa_builder/README.md` — A3M assembly internals.
- `AGENTS.md` (repo root) — design decisions, sequence-source rules, known bugs.
