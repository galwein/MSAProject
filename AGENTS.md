# AGENTS.md

## Learned User Preferences

- Always write a daily summary in `MSAproject.wiki/daily_summaries/` after a work session when asked; match the format of existing files (DD-MM-YYYY.md).
- When proposing a design decision, explain the *why* before presenting the solution — the user regularly asks conceptual follow-up questions before accepting a direction.
- Provide ready-to-copy shell commands for cluster runs; the user copies them directly into an SSH session rather than running them through the IDE.
- When multiple parameter combinations are worth testing, present them as a small table with a one-line explanation of what each run answers, not just a list of commands.
- Prefer iterative POCs: suggest running one thing, inspecting the result, then adjusting — don't propose a full pipeline change without a validation step.
- When the user replies "yes" alone, treat it as approval to proceed with the last proposed plan.
- Keep daily summaries structured with sections: Overview, What We Built / What We Did, Design Questions Explored (with sub-questions), Bug Found and Fixed (if any), POC/Results Summary, Current Status.
- Do not add pipeline documentation or design docs unless explicitly asked; the user asks for them separately.
- When files on the CloudMounter time out, report metadata (file sizes from `ls -la`) as a useful proxy before giving up.
- **Always look for existing scripts first** before writing new ones. Prefer expanding an existing capability over creating from scratch.
- When launching subagents that may modify data or files, instruct them to **audit only and pause for approval** before producing fixes. The user wants to inspect findings before any auto-fix is applied.

## Project Overview

Nanobody (VHH) structure prediction using AlphaFold3 with custom CDR-based MSAs from OAS camel sequences. The project builds domain-specific MSAs by searching CDR3 sequences against a 130M-entry OAS camel database, then injects them into AF3 for structure prediction.

## Cluster & SSH Access

- **Project home**: `/cs/labs/dina/lotemtzur/MSAproject` (note: lowercase 'p' in project)
- **User**: `galwein`
- **Conda env**: `/cs/labs/dina/galwein/rmsd_env_py39` (has MMseqs2 at `bin/mmseqs`)
- **CPU jobs (MSA pipeline)**: run on **cinder**
- **GPU jobs (AF3 inference)**: run on **phoenix**
- CloudMounter mount (when available): `/Users/gal/Library/CloudStorage/CloudMounter-huji-cluster-lotem/MSAproject/`

```bash
# IMPORTANT: Use `bash -l -c '...'` to get SLURM commands in PATH
ssh cinder "bash -l -c 'squeue -u galwein'"
ssh phoenix "bash -l -c 'sacct -u galwein --starttime=2026-05-01 --format=JobID,JobName%30,State,Elapsed -n'"

# Submit AF3 inference (phoenix, GPU)
ssh phoenix "bash -l -c 'cd /cs/labs/dina/lotemtzur/MSAproject && sbatch --job-name=af3_msa_TARGET scripts/af_runners/run_af3_msa1984csv.sh TARGET'"

# Submit MSA pipeline (cinder, CPU)
ssh cinder "bash -l -c 'cd /cs/labs/dina/lotemtzur/MSAproject && sbatch --job-name=msa_TARGET scripts/cdr_search/run_msa_pipeline.sh TARGET data/benchAbsGray/cdrs.tsv exhaustive 1984csv'"
```

Gateway nodes have SLURM only via login shell (`bash -l`), not default zsh.

## Directory Structure

```
/cs/labs/dina/lotemtzur/MSAproject/
├── data/
│   ├── benchAbsGray/                   # Primary dataset (60 nanobody PDBs)
│   │   ├── Nb_Bound_meta.csv           # 60 rows, 53 unique PDBs
│   │   ├── Nb_Unbound_meta.csv         # 10 rows, 8 unique PDBs
│   │   ├── Xtal/nanobody/              # Crystal structures (renum_*.pdb)
│   │   ├── AF3/nanobody/               # AF3 baseline predictions
│   │   ├── af3_jobs_subset36/          # Base job JSONs (no MSA)
│   │   ├── af3_jobs_subset36_msa_1984csv/  # Job JSONs with injected MSAs
│   │   └── results/                    # Comparison CSVs and plots
│   ├── benchAbsGray_pdb_seqs/          # PDB-deposited sequences
│   │   └── vh_fastas_vh_only/          # Clean VH FASTAs (source of truth)
│   └── oas_unpaired_camels/            # OAS camel sequence CSVs
├── mmseqs_cdr_db/                      # CDR3 MMseqs2 databases
│   ├── cdr3_db_all                     # Old 1.4M DB
│   └── cdr3_db_1984csv                 # New 130M-entry DB
├── results/
│   ├── inference_subset36/             # Baseline AF3 (36 targets, has _data.json with templates)
│   ├── inference_msa_1984csv/          # Custom MSA inference (30 targets)
│   ├── msa_default_1984csv/            # MSA pipeline output (hits.a3m per target)
│   └── msa_k5_1984csv/                 # MSA k=5 from 130M DB
├── scripts/
│   ├── af_job_generators/              # Generate AF3 job JSONs from FASTA
│   ├── af_runners/                     # SLURM scripts for AF3 inference
│   ├── analysis/                       # compare_runs.py, RMSD scripts
│   ├── cdr_search/                     # MMseqs2 CDR search + MSA pipeline
│   ├── inference/                      # End-to-end inference wrappers + user guide (see scripts/inference/README.md)
│   ├── msa_builder/                    # A3M construction + assembly: matches_to_fasta.py, build_a3m.py, inject_msa_to_af3_json.py, patch_missing_msa_fields.py
│   └── tools/                          # Utilities
└── venvs/
```

## Pipeline Steps

1. **CDR3 Search**: `scripts/cdr_search/mmseqs_cdr_search.py` — searches CDR3 against OAS DB
2. **MSA Build**: `scripts/msa_builder/matches_to_fasta.py` + `build_a3m.py` — FASTA → mafft → A3M
3. **Job Assembly**: `scripts/msa_builder/inject_msa_to_af3_json.py --templates-from <baseline_data.json>` then `scripts/msa_builder/patch_missing_msa_fields.py` — injects A3M + baseline templates into job JSON and back-fills `pairedMsa=""` / `templates=[]` if missing
4. **AF3 Inference**: `scripts/af_runners/run_af_gpu_on_all_jobs.sh -i <jobs> -o <out>` — GPU inference on phoenix
5. **Analysis**: `scripts/analysis/compare_runs.py` — RMSD comparison + grid plots

For end-to-end inference on a brand-new nanobody (using the pre-built DBs),
use `scripts/inference/` — six wrappers that chain steps 1–5 with safe
defaults and a copy-paste user guide.

## Sequence Sources (Source of Truth)

- **PDB deposited sequences** (`data/benchAbsGray_pdb_seqs/vh_fastas_vh_only/`): Full VH as deposited by authors (SEQRES record). This is the source of truth for job JSON generation. NOT from crystal coordinates (which may have missing density).
- **CSV metadata** (`Nb_Bound_meta.csv` `Heavy Chain` column): May be truncated at FWR4.
- **Job JSON `sequence` field**: Derived from PDB deposited sequences → canonical.
- **MSA query** (`cdrs.tsv` col 5 → `hits.fasta` first record): Derived from CSV via AbNumber → may be truncated.

## Job Assembly Rules

1. **Templates are required**: AF3 requires `templates` field when `unpairedMsa` is provided. Get templates from baseline inference `_data.json` (e.g., `results/inference_subset36/{pdb}/{pdb}_data.json`).
2. **`pairedMsa` must be present** (can be empty string `""`).
3. **A3M first sequence must exactly equal the job JSON's `sequence`** — otherwise AF3 raises ValueError.
4. Use `scripts/msa_builder/inject_msa_to_af3_json.py --templates-from <baseline_data.json>` for assembly, then `scripts/msa_builder/patch_missing_msa_fields.py` as a safety net for the `pairedMsa`/`templates` fields. (Note: an older `scripts/inject_templates.py` was referenced historically but does not exist in the repo — use the two-step path above. The end-to-end wrapper `scripts/inference/04_inject_msa.sh` does this for you.)

## Key Parameters

- MMseqs2 search: `--cov-mode 2 --coverage 0.0 --evalue 100000 --sensitivity 7.5 --max-seqs 10000`
- E-value was raised from 100→100,000 for 130M DB (e-value scales with DB size)
- CDR1/CDR2 too short for meaningful hits; CDR3 only viable search target
- CDR3 ≤10 aa produces 0 hits (6 targets: 7sqp_0, 7x2l_0, 8c3l_0, 8gni_0, 8oud_0, 8pyr_0)

## Known Issues & Bugs Fixed

- `unpairedMsa` in AF3 **replaces** AF3's own MSA (doesn't supplement it). Merged approach needed.
- **FWR4 truncation bug**: AbNumber sometimes truncates 1-2 C-terminal residues. The MSA pipeline query (from `cdrs.tsv`) can be shorter than the job JSON sequence. Fixed by `inject_templates.py` which pads hit sequences with trailing gaps.
- `fwr4_aa` column is consistently empty in OAS camel AIRR data; it must be in `OPTIONAL_REGION_COLS`, not required.
- `poc_db_comparison.py` had a hardcoded `--cov-mode 1` bug (fixed); cov-mode 1 made CDR3-vs-full-seq search impossible.
- CSV reconstruction over NFS is slow (~2.5h for 3000 hits across 200 files).
- **7q6c_0 wrong-chain crystal (fixed 2026-05-13)**: 7Q6C contains *two distinct nanobodies* (chains H and K). The crystal-extraction pipeline took chain H but the FASTA-extraction pipeline took chain K, so AF3 predicted chain K's structure while RMSD was computed against chain H's coordinates. Symptom was a wildly outlier `custom_cdr3_ca_rmsd = 5.97 Å` (baseline 0.65 Å) for 7q6c_0. **Fix**: replaced `data/benchAbsGray/Xtal/nanobody/bound/renum_7q6c_0.pdb` with chain K from RCSB (renamed to chain H, renumbered 1..N). Original backed up as `bound/renum_7q6c_0.pdb.bak_chainH_2026-05-13`. Both the cluster and local `rmsd_comparison_all_conditions.csv` patched. Audit confirmed this was the only such mismatch across the dataset (35 OK / 1 MISMATCH / 33 NO_DATA). See `2026-05-13.md` daily summary and `structure_examples/dataset_audit/audit_report.md`.

## Learned Workspace Facts

- Chosen pipeline design (Design A): CDR3-only DB + CSV row lookup + mafft → A3M injected into AF3 `unpairedMsa` field. Full-seq DB (Design B/C) was evaluated and rejected (5× fewer hits due to diluted k-mer prefilter).
- **Primary dataset**: benchAbsGray (`data/benchAbsGray/`). Total: 60 unique nanobody PDBs. Also has Boltz-1 and Chai-1 predictions.
- BenchFold and benchAbsGray overlap on only 9 PDBs; they are largely complementary datasets.
- RMSD script (`get_af_cdrs_rmsd.py`) uses AbNumber on sequences directly — does not depend on PDB residue numbering.
- Test CDR3 query used throughout POC: `ARAGEGRSWYPGYYYGMDY` (nanobody `7ox1_0`, CDR3H3, from SAbDab test set).
- Wiki lives at `MSAproject.wiki/` (sibling repo); daily summaries at `MSAproject.wiki/daily_summaries/`.
- Previous BenchFold dataset archived to `data/legacy_benchfold/` (not used, kept for reference).
- **`renum_*.pdb` files are sequentially numbered 1..N along chain H** — no gaps, no insertion codes, chain ID normalized to `H`. This is *not* a Kabat/Chothia/IMGT-numbered scheme. Strictly speaking the RMSD script doesn't need this (it pairs residues by positional index), but renumbering enables consistent residue selections across the dataset for visualization and post-hoc analysis.
- **CDR3 boundaries are not at fixed residue numbers** despite the renumbering. For typical nanobody framework lengths, CDR3 lands around residue 93–102, but this depends on the lengths of FWR1/CDR1/FWR2/CDR2/FWR3 in that specific nanobody. For batch operations (renders, selections), always derive CDR3 range per target via `cdr_indices_from_abnumber(seq)` or by scanning the `YYC…WG.G` motif — don't hardcode H/93-102.
- **Multi-nanobody PDB hazard**: a PDB entry can contain more than one distinct nanobody chain (e.g. 7Q6C has chains H and K, two different VHHs). When the crystal-extraction and FASTA-extraction pipelines disagree on which chain to take for the `_0` label, RMSD numbers become meaningless. Audit found 7q6c_0 was the only such case in benchAbsGray. If extending the dataset, run the audit again — see `structure_examples/dataset_audit/`.
