# Inference Pipeline — Wrapper Quick-Start

Six bash wrappers that chain the full pipeline with production defaults
baked in. Use this when you just want **a prediction for one nanobody** with
no parameter tweaking.

> Need to change a parameter, swap a DB, or run only part of the pipeline?
> See [`README.md`](README.md) — the script-level reference guide.

---

## 0. Prerequisites (do once)

- SSH access to **cinder** (CPU jobs + prep) and **phoenix** (GPU jobs)
- Membership in the `dina` lab group (write access to `/cs/labs/dina/lotemtzur/MSAproject/`)
- A single-record VH FASTA for your target — one chain, the deposited sequence,
  e.g. `myNb_01.fasta`:
  ```
  >myNb_01
  EVQLVESGGGLVQPGGSLRLSCAASGFTFSSYAMSWVRQAPGKGLEWVSAISG...VSS
  ```

The pipeline is 5 mandatory stages + 1 optional analysis stage. Each stage is
**one wrapper script** in `scripts/inference/`. You SSH in once, then copy-paste
the commands stage by stage and wait for the SLURM jobs to finish in between.

## Naming convention

Pick a short, unique `<TARGET>` id (letters, digits, underscores — no spaces).
Used in every path. All outputs land under:

```
/cs/labs/dina/lotemtzur/MSAproject/inference_runs/<TARGET>/
    inputs/<TARGET>.fasta
    vh/<TARGET>.fasta
    cdrs.tsv
    job_base/<TARGET>/<TARGET>.json
    baseline_af3/<TARGET>/      # stage 3 output (incl. _data.json with templates)
    job_with_msa/<TARGET>/<TARGET>.json
    custom_msa_af3/<TARGET>/    # stage 5 output: predicted structure + scores
    rmsd/                       # stage 6 (optional)
```

The MMseqs2 hits land at the shared results path
`results/msa_default_1984csv/<TARGET>/hits.a3m` (this is where all production
MSAs live; the wrappers know to look there).

---

## Pipeline at a glance

| # | Stage | Where | Wall-clock | Wrapper |
|---|---|---|---|---|
| 1 | Extract CDRs + build base job JSON | cinder, no SLURM | seconds | `01_prepare_target.sh` |
| 2 | CDR MMseqs2 search + mafft → `hits.a3m` | cinder, SLURM (CPU) | ~30 min – 2 h | `02_run_msa.sh` |
| 3 | Baseline AF3 (also produces templates we reuse) | phoenix, SLURM (GPU) | ~1 – 3 h | `03_run_baseline_af3.sh` |
| 4 | Inject MSA + templates into a new job JSON | cinder, no SLURM | seconds | `04_inject_msa.sh` |
| 5 | Custom-MSA AF3 inference | phoenix, SLURM (GPU) | ~1 – 3 h | `05_run_custom_msa_af3.sh` |
| 6 | (Optional) RMSD vs a crystal structure | cinder, no SLURM | seconds | `06_compare.sh` |

Stages 3, 4 and 5 are strictly serial: stage 4 needs stage 3's `_data.json`,
stage 5 needs stage 4's job JSON. **Wait for each SLURM job to finish before
running the next wrapper.**

---

## Step-by-step

### Setup (once per session)

```bash
ssh cinder
bash -l    # SLURM commands are only in PATH under a login shell
cd /cs/labs/dina/lotemtzur/MSAproject

# Put your input FASTA somewhere readable, e.g.:
mkdir -p ~/inputs
cp /path/to/myNb_01.fasta ~/inputs/myNb_01.fasta
```

All commands below assume you're at `/cs/labs/dina/lotemtzur/MSAproject` on
**cinder**. The wrappers handle the `sbatch` submissions for you.

---

### Stage 1 — Prepare target (cinder, no SLURM)

*Why:* AF3 needs (a) a job JSON with the VH sequence and (b) a CDR3 string to
search for. AbNumber pulls the CDRs from the VH sequence; `cdrs.tsv` is the
1-row manifest the next stage consumes.

```bash
bash scripts/inference/01_prepare_target.sh myNb_01 ~/inputs/myNb_01.fasta
```

Check:
```bash
column -t -s $'\t' inference_runs/myNb_01/cdrs.tsv
ls inference_runs/myNb_01/job_base/myNb_01/myNb_01.json
```

If the CDR3 column is empty, AbNumber failed (non-Ig sequence, truncated
chain). The MSA stage will then try CDR1/CDR2, but those are usually
too short to produce hits — recall will be very low or zero.

---

### Stage 2 — Build the MSA (cinder, SLURM, ~30 min – 2 h)

*Why:* this is the project's contribution — instead of AF3's generic MSA, we
search the CDR3 against 130M OAS camel CDR3s and build a domain-specific MSA.

```bash
bash scripts/inference/02_run_msa.sh myNb_01
```

The wrapper `sbatch`s `scripts/cdr_search/run_msa_pipeline.sh` with the
production defaults (`default` mode, `1984csv` DB) and prints the JobID.

Monitor:
```bash
squeue -u $USER
sacct -u $USER --starttime=$(date +%F) --format=JobID,JobName%30,State,Elapsed -n
```

When `State = COMPLETED`, verify:
```bash
ls -la results/msa_default_1984csv/myNb_01/hits.a3m
grep -c '^>' results/msa_default_1984csv/myNb_01/hits.a3m   # query + hit count
```

A healthy CDR3 search produces hundreds to thousands of hits. **0 hits** means
the CDR3 was too short (under ~10 aa) for the k-mer prefilter to find
seeds — see *Failure modes*.

---

### Stage 3 — Baseline AF3 (phoenix, SLURM, ~1 – 3 h)

*Why:* we need two things from baseline AF3:
  1. The `_data.json` it produces contains AF3's template search results,
     which stage 4 copies into our custom-MSA job (AF3 requires the
     `templates` field whenever a custom MSA is given).
  2. A baseline structure for stage-6 RMSD comparison.

```bash
# From cinder: hop to phoenix
ssh phoenix
bash -l
cd /cs/labs/dina/lotemtzur/MSAproject

bash scripts/inference/03_run_baseline_af3.sh myNb_01
```

When `State = COMPLETED`, verify:
```bash
ls -la inference_runs/myNb_01/baseline_af3/myNb_01/myNb_01_data.json
ls -la inference_runs/myNb_01/baseline_af3/myNb_01/myNb_01_model.cif
```

---

### Stage 4 — Inject MSA + templates (cinder, no SLURM)

*Why:* combine outputs of stages 2 and 3 into a single AF3 job JSON. The
wrapper:
- injects `hits.a3m` as `unpairedMsa`,
- copies `templates` from the baseline `_data.json`,
- sets `pairedMsa=""` and `templates=[]` defensively if anything is missing
  (AF3 requires all three).

```bash
ssh cinder    # back to cinder
bash -l
cd /cs/labs/dina/lotemtzur/MSAproject

bash scripts/inference/04_inject_msa.sh myNb_01
```

Check:
```bash
ls -la inference_runs/myNb_01/job_with_msa/myNb_01/myNb_01.json
python3 -c "import json; d=json.load(open('inference_runs/myNb_01/job_with_msa/myNb_01/myNb_01.json')); p=d['sequences'][0]['protein']; print('unpairedMsa lines:', p['unpairedMsa'].count(chr(10))+1, 'templates:', len(p['templates']))"
```

---

### Stage 5 — Custom-MSA AF3 inference (phoenix, SLURM, ~1 – 3 h)

*Why:* this is the prediction you came for — AF3 using your CDR-specific MSA
instead of its default MSA.

```bash
ssh phoenix
bash -l
cd /cs/labs/dina/lotemtzur/MSAproject

bash scripts/inference/05_run_custom_msa_af3.sh myNb_01
```

When `State = COMPLETED`, the prediction is at:
```
inference_runs/myNb_01/custom_msa_af3/myNb_01/myNb_01_model.cif
inference_runs/myNb_01/custom_msa_af3/myNb_01/ranking_scores.csv
```

You're done. The CIF can be opened in PyMOL/ChimeraX directly.

---

### Stage 6 (OPTIONAL) — RMSD vs crystal (cinder, no SLURM)

*Why:* if you already have a crystal for this nanobody, compare baseline vs
custom-MSA per-CDR Cα RMSDs to quantify the gain.

```bash
bash scripts/inference/06_compare.sh myNb_01 /path/to/renum_myNb_01.pdb
cat inference_runs/myNb_01/rmsd/summary.txt
```

The crystal PDB should be chain-H, ideally pre-renumbered 1..N
(see `data/benchAbsGray/Xtal/nanobody/` for the established naming pattern).

---

## Running multiple targets

Every wrapper accepts `--from-file <targets.tsv>` instead of a single
`<TARGET>`. One file describes the whole batch; every stage reads it.

### Targets file format

One row per target, tab- or whitespace-separated. Lines starting with `#`
and blank lines are ignored.

```
# target_id           fasta_path                              crystal_pdb (optional, stage 6 only)
myNb_01               ~/inputs/myNb_01.fasta                  ~/crystals/renum_myNb_01.pdb
myNb_02               ~/inputs/myNb_02.fasta
myNb_03               ~/inputs/myNb_03.fasta                  ~/crystals/renum_myNb_03.pdb
```

| Column | Required by | Notes |
|---|---|---|
| 1 — `target_id` | every stage | Used as the per-target dir name and AF3 job name. |
| 2 — `fasta_path` | stage 1 only | Ignored by stages 2-5. |
| 3 — `crystal_pdb` | stage 6 only | Rows with empty col 3 are silently skipped by stage 6. |

A working starter file lives at [`targets.tsv.example`](targets.tsv.example).

### One command per stage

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

**Stages 2 / 3 / 5** submit one SLURM job per row (JobIDs printed as they
go). **Stages 1, 4, 6** iterate the file locally in a single process.

The strict serial dependency 3 → 4 → 5 still holds — wait for **all**
stage-N jobs to finish before launching stage N+1.

---

## Running with non-default parameters (post-tuning recipes)

The wrappers are deliberately parameter-free for the common case. If you
have done tuning and want to run a whole target list with a non-default
recipe, the intended interface is **environment variables**, not new
flags. They compose naturally with `--from-file`.

Today, three knobs are already env-var-overridable through `_lib.sh`:

```bash
SEARCH_MODE=k5  DB_SUFFIX=1984csv  DB_DIR=/some/other/db_dir \
    bash scripts/inference/02_run_msa.sh --from-file targets.tsv
```

Capture a tuned recipe as a `.env` file and `source` it before each
stage so every wrapper sees the same overrides:

```bash
# my_recipe.env
export SEARCH_MODE=k5
export DB_SUFFIX=1984csv

source my_recipe.env
bash scripts/inference/02_run_msa.sh             --from-file targets.tsv
# ...same env applies to every subsequent stage
```

Exposing *additional* knobs (sensitivity, e-value, post-search filters,
etc.) is deferred — see
[`MSA_TUNING_RESEARCH.md` §6](MSA_TUNING_RESEARCH.md#6-post-tuning-mass-running-a-non-default-recipe)
— but the env-var pattern will not change when those land.

---

## Failure modes & fixes

| Symptom | Cause | Fix |
|---|---|---|
| `cdrs.tsv` has empty CDR3 column | AbNumber couldn't annotate (non-Ig, truncated VH) | Re-check the input FASTA is the deposited VH and contains the full domain (≥110 aa, starts with `EVQL`/`QVQL`-like FWR1). |
| `hits.a3m` has only 1 entry (query only) | Query too short for the MMseqs2 k-mer prefilter (k=6 default). A query of length n yields n−k+1 k-mers, so CDR3 = 8 aa → 3 seeds, 10 aa → 5 seeds; recall collapses below ~10 aa. CDR1/CDR2 are inherently 5–7 aa, so the "fallback" rarely rescues anything. | For CDR3 ≈ 7–10 aa, retry with `<SEARCH_MODE>=k5` (`-k 5` widens the prefilter) or `<SEARCH_MODE>=exhaustive` (skips prefilter entirely — slow but exhaustive). Raising `--evalue` or `--max-seqs` will not help when the prefilter found nothing. |
| Stage 3 `_data.json` missing | AF3 GPU job failed/was killed | Check `sacct` — look at the slurm `*.out`/`*.err` for the failed job. Common causes: requested GPU type unavailable, walltime exceeded. Re-submit. |
| Stage 3 or 5 fails with `UNIMPLEMENTED: ... ptxas too old` (or any CUDA / jaxlib error like this) | The job landed on a GPU node whose CUDA driver / ptxas is older than what AF3's jaxlib expects. Deterministic per node — re-running without changing anything will keep failing if the scheduler picks the same node. | (1) Find the node: `ssh phoenix "bash -l -c 'sacct -j <JobID> --format=JobID,NodeList,State -n'"`. (2) Just resubmit once — the scheduler may pick a different node. (3) If it sticks to the bad node, add it to the `--exclude=` list in `run_af_on_gpu.sh` (at repo root) and commit. `khan-02` is already excluded as of 2026-06-01. |
| Stage 5 AF3 raises `ValueError: A3M first sequence mismatch` | `unpairedMsa[0]` ≠ job JSON `sequence` (FWR4 truncation bug) | Re-run stage 4 — it has padding logic. If still failing, the VH FASTA used in stage 1 may differ from the version AbNumber re-emitted; inspect `inference_runs/<TARGET>/vh/<TARGET>.fasta`. |
| Stage 5 AF3 raises `ValueError: pairedMsa missing` | Job JSON missing the field | Re-run stage 4 (the `patch_missing_msa_fields.py` safety net handles this). |
| Stage 6 RMSD wildly worse for custom MSA on one target | Possible multi-nanobody PDB (different chain in crystal vs deposited FASTA) | See `AGENTS.md → 7q6c_0` note — audit which chain is in the crystal. Rare. |

---

## What NOT to touch

- `mmseqs_cdr_db/cdr3_db_1984csv*` — pre-built 130M-entry DB. Rebuilding takes ~24 h.
- `data/oas_unpaired_camels/` — source CSVs for the DB.
- `/cs/usr/bshor/.../localalphafold3/` — AF3 weights and `databases/`.

These are configured automatically by the wrappers. Don't move or rename them.

---

## Where to go deeper

- `scripts/cdr_search/README.md` — MMseqs2 search internals
- `scripts/msa_builder/README.md` — A3M assembly and injection internals
- `AGENTS.md` (repo root) — design decisions, known bugs, sequence-source notes
- `MSAproject.wiki/` — daily summaries of decisions made during development
