#!/bin/bash
#SBATCH --job-name=msa_pipeline
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --time=8:00:00
#SBATCH --output=results/%x_%j.out
#SBATCH --error=results/%x_%j.err
#SBATCH --constraint=avx2

# ==============================================================================
# MSA Pipeline: CDR1+CDR2+CDR3 multi-search → matches.csv → FASTA → A3M
#
# Usage:
#   sbatch --job-name=8oud_0 scripts/cdr_search/run_msa_pipeline.sh 8oud_0 data/benchAbsGray/cdrs.tsv exhaustive
#   sbatch --job-name=8oud_0 scripts/cdr_search/run_msa_pipeline.sh 8oud_0 data/benchAbsGray/cdrs.tsv k5
#   sbatch --job-name=8oud_0 scripts/cdr_search/run_msa_pipeline.sh 8oud_0 data/benchAbsGray/cdrs.tsv exhaustive 1984csv
#   sbatch --job-name=8oud_0 scripts/cdr_search/run_msa_pipeline.sh 8oud_0 data/benchAbsGray/cdrs.tsv exhaustive 1984csv /some/other/db_dir
#
# First argument:  pdb_id (e.g. 8oud_0). Default: 7ox1_0 if omitted.
# Second argument: path to cdrs.tsv manifest. Default: data/benchAbsGray/cdrs.tsv
# Third argument:  search mode: "exhaustive" (default), "k5", or "default" (k=6).
# Fourth argument: DB name suffix. If set, uses cdr{N}_db_{suffix} and
#                  cdr{N}_{suffix}_mapping.json instead of the default DBs.
#                  Example: "1984csv" → cdr3_db_1984csv + cdr3_1984csv_mapping.json
# Fifth argument:  directory containing the CDR DBs. Default: mmseqs_cdr_db.
#                  Use this to point at a DB set stored elsewhere on disk.
#                  Same naming convention applies inside the dir:
#                  <DB_DIR>/cdr{N}_db_{suffix} + <DB_DIR>/cdr{N}_{suffix}_mapping.{json,jsonl}
#
# To run for all nanobodies in a manifest:
#   MANIFEST=data/benchAbsGray/cdrs.tsv
#   MODE=k5   # or: exhaustive, default
#   DB=1984csv  # or: omit for original DBs
#   for id in $(tail -n +2 "$MANIFEST" | cut -f1); do
#     sbatch --job-name="$id" scripts/cdr_search/run_msa_pipeline.sh "$id" "$MANIFEST" "$MODE" "$DB"
#   done
#
# Prerequisite: convert CSVs to FASTAs, then extract CDRs:
#
#   python3 scripts/preprocess/csv_to_fastas.py \
#       --csvs data/benchAbsGray/Nb_Bound_meta.csv data/benchAbsGray/Nb_Unbound_meta.csv \
#       --output-dir data/benchAbsGray/fastas/
#
#   python3 scripts/preprocess/extract_cdrs_from_fasta.py \
#       --fastas-dir data/benchAbsGray/fastas/ \
#       --output-dir data/benchAbsGray/vh_fastas/ \
#       --output-tsv data/benchAbsGray/cdrs.tsv
# ==============================================================================

NANOBODY_NAME="${1:-7ox1_0}"
CDR_MANIFEST="${2:-data/benchAbsGray/cdrs.tsv}"
SEARCH_MODE="${3:-exhaustive}"
DB_NAME="${4:-}"
DB_DIR="${5:-mmseqs_cdr_db}"

if [ -n "$DB_NAME" ]; then
    OUTDIR="results/msa_${SEARCH_MODE}_${DB_NAME}/${NANOBODY_NAME}"
else
    OUTDIR="results/msa_${SEARCH_MODE}/${NANOBODY_NAME}"
fi

echo "Search mode: ${SEARCH_MODE}  →  output: ${OUTDIR}"

# Read CDR sequences and VH FASTA path from the preprocessed manifest
ROW=$(grep -P "^${NANOBODY_NAME}\t" "$CDR_MANIFEST")
if [ -z "$ROW" ]; then
    echo "ERROR: '${NANOBODY_NAME}' not found in manifest ${CDR_MANIFEST}."
    echo "       Run extract_cdrs_from_fasta.py first, or check the pdb_id spelling."
    exit 1
fi
CDR1=$(echo "$ROW" | cut -f2)
CDR2=$(echo "$ROW" | cut -f3)
CDR3=$(echo "$ROW" | cut -f4)
QUERY_FASTA=$(echo "$ROW" | cut -f5)

if [ -z "$CDR3" ]; then
    echo "ERROR: CDR3 is empty for ${NANOBODY_NAME} — AbNumber may have failed. Check the manifest."
    exit 1
fi
echo "CDR1=${CDR1}  CDR2=${CDR2}  CDR3=${CDR3}"
echo "QUERY_FASTA=${QUERY_FASTA}"

# Warn when CDR3 is shorter than 8 aa: MMseqs2 k-mer prefilter (k=6) gets
# only 1-2 seeds from a ≤7 aa query, giving essentially random recall.
# We skip CDR3 search in that case. CDR1/CDR2 are tried but they're
# inherently 5-7 aa (also below k=6), so they rarely rescue the MSA —
# expect a query-only A3M for ultra-short CDR3 targets.
CDR3_LEN=${#CDR3}
if [ "$CDR3_LEN" -lt 8 ]; then
    echo "WARNING: CDR3 '${CDR3}' is only ${CDR3_LEN} aa — too short for the MMseqs2 k-mer prefilter (k=6). CDR3 search will be skipped. CDR1/CDR2 will still be tried but they are usually too short (5-7 aa) to produce hits either, so the resulting MSA may contain only the query. Consider re-running with SEARCH_MODE=k5 or exhaustive if you need a deeper MSA."
    CDR3=""
fi

# DB paths (built by build_cdr_dbs.sh)
# Supports both .json (legacy) and .jsonl (streaming) mapping formats
_find_mapping() {
    local base="$1"
    if [ -f "${base}.jsonl" ]; then echo "${base}.jsonl"
    elif [ -f "${base}.json" ]; then echo "${base}.json"
    else echo "${base}.json"  # fallback, will fail at search time with clear error
    fi
}

if [ -n "$DB_NAME" ]; then
    CDR1_DB="${DB_DIR}/cdr1_db_${DB_NAME}"
    CDR1_MAP=$(_find_mapping "${DB_DIR}/cdr1_${DB_NAME}_mapping")
    CDR2_DB="${DB_DIR}/cdr2_db_${DB_NAME}"
    CDR2_MAP=$(_find_mapping "${DB_DIR}/cdr2_${DB_NAME}_mapping")
    CDR3_DB="${DB_DIR}/cdr3_db_${DB_NAME}"
    CDR3_MAP=$(_find_mapping "${DB_DIR}/cdr3_${DB_NAME}_mapping")
else
    CDR1_DB="${DB_DIR}/cdr1_db"
    CDR1_MAP=$(_find_mapping "${DB_DIR}/cdr1_mapping")
    CDR2_DB="${DB_DIR}/cdr2_db"
    CDR2_MAP=$(_find_mapping "${DB_DIR}/cdr2_mapping")
    CDR3_DB="${DB_DIR}/cdr3_db_all"
    CDR3_MAP=$(_find_mapping "${DB_DIR}/cdr3_mapping")
fi
echo "DB dir: $DB_DIR  (suffix: ${DB_NAME:-<default>})"

# ==============================================================================

umask 003
mkdir -p "$OUTDIR"

# Activate conda env
source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate /cs/labs/dina/galwein/rmsd_env_py39

# Select the right mmseqs binary for this node's CPU
MMSEQS_BIN=$(which mmseqs)
if ! $MMSEQS_BIN version &>/dev/null; then
    CONDA_BIN=$(dirname $MMSEQS_BIN)
    for candidate in mmseqs_sse41 mmseqs_sse2; do
        if [ -x "$CONDA_BIN/$candidate" ] && $CONDA_BIN/$candidate version &>/dev/null; then
            MMSEQS_BIN="$CONDA_BIN/$candidate"
            echo "Using fallback MMseqs2 binary: $MMSEQS_BIN"
            break
        fi
    done
fi
echo "MMseqs2 binary: $MMSEQS_BIN  ($(hostname))"
export MMSEQS="$MMSEQS_BIN"

# ==============================================================================
echo "=============================="
echo "[1/3] Multi-CDR search"
echo "=============================="
# Clean stale results from previous runs to avoid silently reusing old data
rm -f "$OUTDIR/matches.csv" "$OUTDIR/hits.fasta" "$OUTDIR/hits.a3m"
rm -rf "$OUTDIR/mmseqs_tmp"

# Build args for each CDR only when non-empty. CDR1/CDR2 may be blank for
# unusual sequences; CDR3 may be cleared above if too short for k-mer search.
CDR1_ARGS=""
CDR2_ARGS=""
CDR3_ARGS=""
[ -n "$CDR1" ] && CDR1_ARGS="--cdr1 $CDR1 --cdr1-db $CDR1_DB --cdr1-mapping $CDR1_MAP"
[ -n "$CDR2" ] && CDR2_ARGS="--cdr2 $CDR2 --cdr2-db $CDR2_DB --cdr2-mapping $CDR2_MAP"
[ -n "$CDR3" ] && CDR3_ARGS="--cdr3 $CDR3 --cdr3-db $CDR3_DB --cdr3-mapping $CDR3_MAP"

if [ -z "$CDR1_ARGS" ] && [ -z "$CDR2_ARGS" ] && [ -z "$CDR3_ARGS" ]; then
    echo "ERROR: No usable CDR queries for ${NANOBODY_NAME} (CDR1/CDR2 empty, CDR3 too short). Cannot search."
    exit 1
fi

# Build search-mode-specific flags
# E-value must scale with DB size (e-value = p_value × db_size).
# For the old 1.4M DB, --evalue 100 worked. For 130M+ DBs, we need ~10000.
# Use 100000 to be safe across all DB sizes since we filter by identity downstream.
SEARCH_FLAGS="--sensitivity 7.5 --coverage 0.0 --evalue 100000"
case "$SEARCH_MODE" in
    exhaustive)
        SEARCH_FLAGS="$SEARCH_FLAGS --exhaustive-search"
        ;;
    k5)
        SEARCH_FLAGS="$SEARCH_FLAGS -k 5"
        ;;
    default)
        # k=auto (k=6 at s=7.5)
        ;;
    *)
        echo "ERROR: Unknown search mode '${SEARCH_MODE}'. Use: exhaustive, k5, or default."
        exit 1
        ;;
esac
echo "Search flags: $SEARCH_FLAGS"

python3 scripts/cdr_search/mmseqs_cdr_search.py multi-search \
    $CDR1_ARGS \
    $CDR2_ARGS \
    $CDR3_ARGS \
    --output "$OUTDIR/matches.csv" \
    $SEARCH_FLAGS \
    --temp-dir "$OUTDIR/mmseqs_tmp"

if [ ! -s "$OUTDIR/matches.csv" ]; then
    echo "ERROR: matches.csv is empty or missing — aborting."
    exit 1
fi

# ==============================================================================
echo "=============================="
echo "[2/3] Reconstruct full-VH FASTA"
echo "=============================="
python3 scripts/msa_builder/matches_to_fasta.py \
    --matches   "$OUTDIR/matches.csv" \
    --query-fasta "$QUERY_FASTA" \
    --output    "$OUTDIR/hits.fasta"

# ==============================================================================
echo "=============================="
echo "[3/3] Build A3M (mafft)"
echo "=============================="
python3 scripts/msa_builder/build_a3m.py \
    --input   "$OUTDIR/hits.fasta" \
    --output  "$OUTDIR/hits.a3m" \
    --threads 4

echo "=============================="
echo "Done. Output: $OUTDIR/hits.a3m"
echo "=============================="
