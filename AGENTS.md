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

## Learned Workspace Facts

- Cluster path: `/cs/labs/dina/lotemtzur/MSAproject` on HUJI (accessed via CloudMounter at `/Users/gal/Library/CloudStorage/CloudMounter-huji-cluster-lotem/MSAproject/`).
- Cluster conda env for all script runs: `rmsd_env_py39` at `/cs/labs/dina/galwein/rmsd_env_py39`; MMseqs2 binary is inside it at `.../bin/mmseqs`.
- OAS camel sequence data: `data/oas_unpaired_camels/*.csv` (~1.4M sequences across multiple CSVs).
- SAbDab test nanobody FASTAs: `data/sabdab_test/fastas/`.
- CDR3 MMseqs2 DB: `mmseqs_cdr_db/cdr3_db_all`; mapping JSON: `mmseqs_cdr_db/cdr3_mapping.json`.
- Chosen pipeline design (Design A): CDR3-only DB + CSV row lookup + mafft → A3M injected into AF3 `unpairedMsa` field. Full-seq DB (Design B/C) was evaluated and rejected (5× fewer hits due to diluted k-mer prefilter).
- **Primary dataset**: benchAbsGray (`data/benchAbsGray/`). CSVs: `Nb_Bound_meta.csv` (60 rows, 53 unique PDBs, includes VH + antigen sequences), `Nb_Unbound_meta.csv` (10 rows, 8 unique PDBs, VH sequences only). Total: 60 unique nanobody PDBs. Crystal structures already provided in `Xtal/nanobody/{bound,unbound}/`; AF3 baseline predictions in `AF3/nanobody/`. Also has Boltz-1 and Chai-1 predictions.
- Previous BenchFold dataset and SAbDab preprocessing files archived to `data/legacy_benchfold/` (not used, kept for reference). Old scripts: `filter_benchfold_sabdab.py`, `sabdab_downloader.py`, old SAbDab summaries.
- BenchFold and benchAbsGray overlap on only 9 PDBs; they are largely complementary datasets.
- RMSD script (`get_af_cdrs_rmsd.py`) uses AbNumber on sequences directly — does not depend on PDB residue numbering. IMGT-renumbered PDBs give no advantage over RCSB originals.
- Data preprocessing flow (new): benchAbsGray CSVs already contain VH sequences → `extract_sabdab_cdrs.py` can extract CDRs directly from CSV `Heavy Chain` column → CDR search → MSA builder. No SAbDab download needed for sequences.
- PDB structures for RMSD: already present in `data/benchAbsGray/Xtal/nanobody/` — renumbered PDB files (`renum_*.pdb`).
- `fwr4_aa` column is consistently empty in OAS camel AIRR data; it must be in `OPTIONAL_REGION_COLS`, not required.
- `poc_db_comparison.py` had a hardcoded `--cov-mode 1` bug (fixed to default `2`); cov-mode 1 made the CDR3-vs-full-seq search mathematically impossible to return hits.
- Confirmed production MMseqs2 search settings: `--cov-mode 2 --coverage 0.0 --evalue 100 --sensitivity 7.5 --max-seqs 10000`. Coverage 0.5 drops only 1/122 hits; coverage 0.8 drops 93%; identity 0.3 has zero effect (all hits already ≥48% pident). Lowering thresholds is preferred — all hits are already high quality; the bottleneck is DB size (1.4M sequences → 122 hits = 0.009% hit rate).
- Primary next priority: expand the OAS camel DB (more CSVs) to increase MSA depth. Current MSA (~121 sequences) is very sparse for AF3 which benefits from hundreds to thousands of sequences.
- Scripts are organised in subdirectories: `msa_builder/`, `af_job_generators/`, `af_runners/`, `cdr_search/`, `analysis_scripts/`.
- Wiki lives at `MSAproject.wiki/` (sibling repo); daily summaries at `MSAproject.wiki/daily_summaries/`.
- Test CDR3 query used throughout POC: `ARAGEGRSWYPGYYYGMDY` (nanobody `7ox1_0`, CDR3H3, from SAbDab test set).
- AF3 custom MSA is injected via the `unpairedMsa` field in the job JSON; AF3's own `--db_dir` pipeline cannot be used for CDR3-driven selection.
