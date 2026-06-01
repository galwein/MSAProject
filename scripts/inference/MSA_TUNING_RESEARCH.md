# MSA Tuning — Research Plan

**Status:** plan only — no automation. Investigation track to decide whether
post-search MSA filtering improves the custom-MSA + AF3 pipeline.

**Scope:**
1. Post-search filters (clustering, length, top-N, re-ranking, OAS metadata)
   that don't exist in the pipeline today.
2. One *search-time* knob that the underlying tool supports but the
   wrappers never invoke: `--identity`.

This plan is **dataset-agnostic** by design — when the extended dataset is
ready, fill in the actual target list in the *Target subset* section below.

---

## 1. Goal & hypothesis

The current pipeline runs MMseqs2 with a fixed search configuration and
pours **all** deduplicated hits into mafft → A3M → AF3. We hypothesise
that this MSA is **noisier than it needs to be**: it likely contains
truncated OAS entries, near-duplicate clones from over-sequenced donors,
and distant hits whose CDR3-similarity is the only thing linking them
to the query.

**Hypothesis:** filtering or re-ranking the hits between search and AF3
improves the predicted-vs-crystal CDR3 RMSD (the metric our existing
benchmark already tracks).

A secondary, weaker, hypothesis: a smaller curated MSA may produce
*faster* AF3 runs with no quality loss.

---

## 2. Baseline

Reference numbers to compare against:

- **File:** `data/benchAbsGray/results/rmsd_comparison_all_conditions.csv`
- **Condition:** `custom_cdr3_ca_rmsd` (the existing custom-MSA column —
  whatever it is currently in the file).
- **Pipeline:** stages 1-5 with production defaults
  (`SEARCH_MODE=default`, `DB_SUFFIX=1984csv`).

For each experiment we record the **delta** (filtered − baseline) per
target, not raw RMSDs, so the result is robust to changes in the
underlying benchmark composition.

---

## 3. Experimental design

### 3.0 In-search vs post-search filtering — design rule

| | In-search filter | Post-search filter |
|---|---|---|
| **Tuning iteration cost** | High — re-run MMseqs2 (~30 min) per setting change | Low — one MMseqs2 run feeds N experiments |
| **Production cost (once tuned)** | Low — smaller intermediate files, less wasted work | Higher — keep the full hit set around |
| **Reversibility** | Once filtered out, hits are gone | Always recoverable; can re-filter at any threshold |
| **Available semantics** | Whatever MMseqs2 exposes (`--evalue`, `--coverage`, `--identity`, `-k`) | Arbitrary — anything you can write in Python (length, CDR rerank, OAS metadata, clustering) |

**Rule of thumb: *tune* post-search; *deploy* in-search where possible.**

For each experiment in §4 we tag where it sits (`IN-SEARCH`,
`POST-SEARCH`, or `BOTH-AVAILABLE` when the same effect can be achieved
both ways). For any post-search winner that has an in-search equivalent,
the integration step (§5) prefers the in-search form for the final
shipped configuration — it's cheaper at run-time and produces smaller
files.

### 3.1 What we re-run, what we re-use

| Stage | Re-run per experiment? | Notes |
|---|---|---|
| 1 (CDR extraction, base JSON) | **No** — input doesn't change | |
| 2 (MMseqs2 search → `hits.a3m`) | **Only for experiments that change search-time params (E3, E4-variant)** | The unfiltered `matches.csv` and `hits.fasta` from the baseline run are the input to every post-search filter (E1, E2, E4-by-score, E5, E6) |
| 3 (baseline AF3 → templates) | **No** — same templates work | |
| 4 (inject MSA + templates) | **Yes** — different A3M each time | |
| 5 (custom-MSA AF3) | **Yes** — this is the measurement | |
| 6 (RMSD vs crystal) | **Yes** | |

This keeps the per-experiment cost to **stages 4 + 5 + 6** for almost
everything → ~1 GPU job per (target × setting).

### 3.2 Target subset

Selection criteria (fill in actual IDs when the extended dataset is ready):

- **~10 targets** for the initial cheap iteration loop.
- Spread along two axes:
  - **CDR3 length** — at least 2 targets in each of:
    short (≤ 12 aa), medium (13-17 aa), long (≥ 18 aa).
  - **Baseline custom-MSA CDR3 RMSD** — at least 2 in each of:
    "easy" (< 1.0 Å), "medium" (1.0-2.0 Å), "hard" (> 2.0 Å).
- All targets must have a usable crystal in `data/.../Xtal/` (chain H,
  pre-renumbered) so stage 6 can produce RMSDs.
- **Avoid the multi-nanobody hazard** (see `AGENTS.md → 7q6c_0` note) —
  do a chain-mismatch audit on any new targets before inclusion.

Expand to a **full set (~30-60 targets)** for any filter that wins on
the cheap subset, before integrating into the production pipeline.

| Tier | N | Purpose |
|---|---|---|
| Tier 0 (sanity) | 1 (e.g. `7ox1_sanity`) | One-shot smoke test of each filter implementation. |
| Tier 1 (screening) | ~10 | Cheap pass over every experiment in §4. |
| Tier 2 (finalists) | ~30-60 | Only the filters that win in Tier 1. |

### 3.3 Metric

- **Primary:** per-target Δ CDR3 Cα RMSD = `RMSD_filtered − RMSD_baseline`.
  Computed by `scripts/analysis/get_af_cdrs_rmsd.py` (wrapper:
  `06_compare.sh`).
- **Secondary (optional):** A3M depth before vs after filtering;
  AF3 wall-clock per target.

Report per-experiment:

| Stat | Why |
|---|---|
| Median Δ across targets | central tendency |
| Worst Δ (most negative = biggest improvement; most positive = biggest regression) | tail behaviour |
| # targets improved by > 0.1 Å | win count |
| # targets regressed by > 0.3 Å | regression count |

### 3.4 Decision criterion

A filter setting **wins** if **all three** hold on Tier 1:

1. Median Δ ≤ −0.1 Å (i.e. improvement of at least 0.1 Å), AND
2. No target regresses by more than 0.3 Å, AND
3. ≥ 50 % of targets improve.

A winner advances to Tier 2 for confirmation; persistent winners get
integrated as an optional flag (initially defaulting to OFF).

---

## 4. Experiments (priority order)

Cheapest → most expensive. Stop early if E1-E4 produce no winners.

### E1 — Length filter   `POST-SEARCH`

**Hypothesis:** OAS hits whose full-VH length differs substantially from
the query are likely truncated reads or different germline families, and
add noise without signal.

**Implementation:** filter `hits.fasta` (output of `matches_to_fasta.py`)
before `build_a3m.py`. Drop any sequence whose length is outside
`(1 ± δ) × len(query)`.

**Parameter sweep:**

| Setting | δ | Question it answers |
|---|---|---|
| L0 | — (baseline) | reference |
| L1 | ±5 % | does strict length matching help? |
| L2 | ±10 % | what's the loosest filter that's still useful? |
| L3 | ±20 % | does dropping only obviously truncated entries help? |

**Cost:** 10 targets × 3 non-baseline settings = 30 stage-4-5-6 runs.

### E2 — Identity-based clustering   `POST-SEARCH` (in-search has no clustering)

**Hypothesis:** OAS over-samples certain donors / clones; near-duplicate
hits dominate the MSA without contributing extra information.

**Implementation:** cluster `hits.fasta` with `cd-hit -c <id>` or
`mmseqs easy-cluster --min-seq-id <id>` between `matches_to_fasta.py`
and `build_a3m.py`. Keep one representative per cluster (the centroid).

**Parameter sweep:**

| Setting | Cluster threshold | Question it answers |
|---|---|---|
| C0 | — (baseline) | reference |
| C1 | 99 % | drop only exact / near-exact duplicates |
| C2 | 95 % | standard MSA hygiene |
| C3 | 90 % | aggressive deduplication |

**Cost:** 10 × 3 = 30 runs.

### E3 — `--identity` search-time filter   `IN-SEARCH` (no post-search equivalent worth building — clustering covers it better)

*(already supported by `mmseqs_cdr_search.py`; never invoked by
`run_msa_pipeline.sh`)*

**Hypothesis:** Filtering at the search level by CDR3 % identity to the
query removes very weak hits before they ever enter the A3M.

**Implementation:** call `mmseqs_cdr_search.py multi-search ... --identity <X>`
directly (skip the wrapper for this experiment, or add an env-var hook
to `run_msa_pipeline.sh`).

**Parameter sweep:**

| Setting | --identity | Question it answers |
|---|---|---|
| I0 | 0.0 (baseline) | reference |
| I1 | 0.30 | drop only the noise floor |
| I2 | 0.50 | tight CDR3-similarity neighbourhood |

**Cost:** stage 2 is re-run too here → 10 × 2 non-baseline × (stage 2 + 4 + 5 + 6).

### E4 — Top-N depth cap   `BOTH-AVAILABLE` — post-search for tuning (cheap A/B); for production, MMseqs2's `--max-seqs` is the in-search equivalent (currently 10000 per CDR; lower it for the winning N)

**Hypothesis:** AF3 has diminishing returns past some MSA depth. A
smaller curated MSA may match or beat a deeper noisier one — and is
cheaper at inference time.

**Implementation:** truncate the A3M after the first N hit rows. Two
variants — (a) **by score**: keep top-N by MMseqs2 e-value; (b)
**random**: random sample N rows for variance control.

**Parameter sweep:**

| Setting | N | Variant | Question it answers |
|---|---|---|---|
| D0 | uncapped | — | baseline |
| D1 | 32 | by-score | very small MSA — does this collapse? |
| D2 | 256 | by-score | typical AF2-era MSA size |
| D3 | 1024 | by-score | matches AF3 internal cap (?) |
| D4 | 4096 | by-score | most of the current MSA |
| D5 | 256 | random | does ranking matter? |

**Cost:** 10 × 5 non-baseline = 50 runs.

### E5 — CDR-similarity rerank (deferred)   `POST-SEARCH` only

**Hypothesis:** ranking by combined CDR1+CDR2+CDR3 similarity to the
query (not just CDR3-match score) yields a better top-N.

**Why deferred:** only meaningful if E4 shows that *ranking matters* (D2
vs D5 differ noticeably). If random and by-score give the same RMSD,
ranking is a non-issue and we skip this experiment.

### E6 — OAS metadata filter (investigation step first)   `POST-SEARCH` only (metadata isn't available to MMseqs2 at search time)

**Hypothesis:** dropping low-quality / unusual OAS entries (e.g. low
read coverage, non-canonical isotype) improves signal.

**Step 0 — investigation (no AF3 runs):** for a single representative
target, inspect which AIRR/OAS columns are populated and which have
useful signal. Common candidates: `productive`, `vj_in_frame`,
`stop_codon`, `complete_vdj`, `c_call` (constant region), donor /
study ID for diversity.

**Step 1:** if any column looks promising, sweep it the same way as
E1/E2/E4.

**Cost:** Step 0 is free. Step 1 cost depends on what gets selected.

---

## 5. Implementation plan

Per AGENTS.md user preference (**always look for existing scripts first,
prefer expanding existing capabilities**):

- **E1, E2, E4, E6** all filter the FASTA/A3M between
  `matches_to_fasta.py` and `build_a3m.py`. Build them as a single
  `scripts/msa_builder/filter_msa.py` with subcommands (`length`,
  `cluster`, `top-n`, `metadata`) — composable so a single experiment
  can chain filters.
- **E3** is the only experiment that re-runs the search; for this one
  modify `mmseqs_cdr_search.py multi-search` invocation directly.
- The wrapper `04_inject_msa.sh` should keep working unchanged — it
  takes whatever A3M lives at `results/msa_<MODE>_<DB>/<TARGET>/hits.a3m`.
  For experiments, write the filtered A3M to a sibling path like
  `results/msa_<MODE>_<DB>_<FILTER>/<TARGET>/hits.a3m` and point the
  injection at that.

No filter is wired into the production pipeline until §3.4 says so.
Even then, it ships as an opt-in flag, default OFF — and §3.0 says
prefer the in-search form for the production deployment when one exists.

---

## 6. Post-tuning: mass-running a non-default recipe

Distinct from the experiments themselves: once a particular combination
of params is identified as a winner, users will want to run **all
targets** through that exact recipe — without retyping flags or hacking
the wrapper.

**Design (deferred until tuning identifies which knobs matter):**

- Make every tuned parameter overridable via an **environment variable**
  in the wrappers. Defaults live in `_lib.sh` and `run_msa_pipeline.sh`
  as `"${VAR:-<default>}"`, so unset = current production behaviour.
- A "recipe" is then a `.env` file users can `source` before invoking
  any stage. Example structure:

  ```bash
  # recipes/tuning_v2.env
  export SEARCH_MODE=k5
  export DB_SUFFIX=1984csv
  export DB_DIR=mmseqs_cdr_db
  export MSA_SENSITIVITY=4
  export MSA_EVALUE=1000
  export MSA_FILTER_LENGTH_DELTA=0.10
  export MSA_FILTER_CLUSTER_ID=0.95
  export MSA_FILTER_TOP_N=512
  ```

  Mass-run for a tuned recipe:

  ```bash
  source recipes/tuning_v2.env
  bash scripts/inference/02_run_msa.sh             --from-file targets.tsv
  # wait for COMPLETED, then on phoenix:
  bash scripts/inference/03_run_baseline_af3.sh    --from-file targets.tsv
  # ... etc.
  ```

- Each winning recipe is a single, reproducible, reviewable artifact
  (file in the repo). The wrappers themselves stay parameter-free.

**Why env vars over new flags:**

- Plays naturally with `--from-file` batch mode (no per-target re-spec).
- Zero churn on the wrapper interface; defaults stay clean.
- A recipe is one file, not a long argv users have to remember.

**What's needed to ship it (do later, not now):**

1. Convert hardcoded constants in `_lib.sh` and `run_msa_pipeline.sh`
   to `"${VAR:-<default>}"`.
2. Thread new env vars through `run_msa_pipeline.sh` into the
   `mmseqs_cdr_search.py multi-search` call.
3. For each post-search filter that wins, add a matching env var that
   `04_inject_msa.sh` reads to decide what A3M to use (filtered vs raw).
4. Ship `recipes/production.env` (= current defaults) and any winning
   recipes that emerge from the experiments in §4.

We **don't** implement this until §3.4 marks at least one experiment
as a winner — until then, the only knobs worth exposing are the ones we
already have (`SEARCH_MODE`, `DB_SUFFIX`, `DB_DIR`), and those can be
exposed in a 3-line change to `_lib.sh` if the need arises before
tuning concludes.

---

## 7. Open questions

- **Compute budget.** Tier 1 totals ~140 AF3 runs (~140-420 GPU-h
  depending on chain length and queue contention). Tier 2 multiplies by
  3-6×. Confirm GPU availability before starting.
- **Extended dataset readiness.** Substitute the new targets into §3.2
  once the audit (chain-mismatch, crystal availability) is done.
- **Multi-filter combinations.** Should we test combinations (e.g.
  L2 + C2 + D2) after the single-filter experiments, or call it done if
  individual filters underperform?

---

## 8. Status log

| Date | Note |
|---|---|
| 2026-06-01 | Plan drafted. Awaiting extended dataset to fill in target IDs in §3.2. |
| 2026-06-01 | Added §3.0 (in-search vs post-search trade-off) and §6 (post-tuning mass-run via env-var recipes). No code changes yet. |
