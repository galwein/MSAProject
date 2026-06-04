# MSAproject

> **🚀 Quick-start — predict the structure of a new nanobody:** see [**`scripts/inference/README.md`**](scripts/inference/README.md).

Nanobody (VHH) structure prediction with **AlphaFold3 + custom CDR-based MSAs**.

We build domain-specific MSAs by searching a query nanobody's **CDR3** against the
Observed Antibody Space (OAS) camel database, reconstruct full VH sequences from
the hits, align them with MAFFT, and inject the result into AF3 via the
`unpairedMsa` field. Compared with AF3's default MSA, this typically yields
better CDR loop accuracy.

## Layout

| Path | What |
|---|---|
| `scripts/cdr_search/`  | MMseqs2 CDR3 search + MSA pipeline orchestrator |
| `scripts/msa_builder/` | FASTA → MAFFT → A3M, then injection into AF3 job JSONs |
| `scripts/af_runners/`  | SLURM scripts for AF3 inference on GPU (phoenix) |
| `scripts/inference/`   | End-to-end wrappers for a brand-new nanobody (see its README) |
| `scripts/analysis/`    | RMSD comparisons + plots vs. crystal structures |
| `data/`                | Benchmarks (benchAbsGray), OAS camel CSVs (cluster only) |
| `results/`             | MSAs, AF3 predictions, RMSD CSVs (cluster only) |

## Cluster

- Project home: `/cs/labs/dina/lotemtzur/MSAproject`
- CPU jobs (MSA pipeline): **cinder**
- GPU jobs (AF3 inference): **phoenix**
- Pre-built CDR3 DBs: `mmseqs_cdr_db/cdr3_db_1984csv` (130M seqs), chunked
  `cdr3_db_full_slim_c00..c09` (full OAS ~2B seqs, 10 shards)

## Documentation

All design rationale, daily progress, audits, and reference notes live in the
[**wiki**](../../wiki). Start here:

- **[Home](../../wiki/Home)** — entry point
- **[MSA Pipeline Design](../../wiki/MSA-Pipeline-Design)** — why CDR3-only + CSV row lookup
  (Design A) and not full-seq DB (Design B/C)
- **[daily_summaries/](../../wiki/daily_summaries)** — session-by-session log of
  experiments, bugs found, decisions made

