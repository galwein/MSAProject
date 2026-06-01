# _lib.sh — shared helpers for scripts/inference/*.sh
#
# Source this from each stage wrapper. Defines per-target paths and small
# utility functions. All wrappers MUST be run from the project root
# (/cs/labs/dina/lotemtzur/MSAproject) on cinder.

set -euo pipefail
umask 003

# Resolve project root from this file's location (scripts/inference/_lib.sh -> ../..)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

# Pre-built artifacts every wrapper reuses.
# These are env-var-overridable so users can `source recipes/<name>.env`
# before invoking a wrapper without editing any code (see WRAPPERS.md →
# "Running with non-default parameters").
DB_SUFFIX="${DB_SUFFIX:-1984csv}"            # 130M-entry OAS camel DB
SEARCH_MODE="${SEARCH_MODE:-default}"        # MMseqs2 k=6 at s=7.5 (production)
DB_DIR="${DB_DIR:-mmseqs_cdr_db}"            # CDR-DB directory (positional 5th arg of run_msa_pipeline.sh)
CDR_MANIFEST_REL=""                          # set per-target by 01_prepare_target.sh
AF3_CONDA_ENV="/cs/labs/dina/galwein/rmsd_env_py39"

# --- per-target layout helpers ---------------------------------------------

target_root()        { echo "$PROJECT_ROOT/inference_runs/$1"; }
inputs_dir()         { echo "$(target_root "$1")/inputs"; }
vh_dir()             { echo "$(target_root "$1")/vh"; }
cdrs_tsv()           { echo "$(target_root "$1")/cdrs.tsv"; }
job_base_dir()       { echo "$(target_root "$1")/job_base"; }
job_base_json()      { echo "$(job_base_dir "$1")/$1/$1.json"; }
msa_a3m()            { echo "$PROJECT_ROOT/results/msa_${SEARCH_MODE}_${DB_SUFFIX}/$1/hits.a3m"; }
baseline_af3_dir()   { echo "$(target_root "$1")/baseline_af3"; }
baseline_data_json() { echo "$(baseline_af3_dir "$1")/$1/${1}_data.json"; }
job_with_msa_dir()   { echo "$(target_root "$1")/job_with_msa"; }
job_with_msa_json()  { echo "$(job_with_msa_dir "$1")/$1/$1.json"; }
custom_af3_dir()     { echo "$(target_root "$1")/custom_msa_af3"; }
rmsd_dir()           { echo "$(target_root "$1")/rmsd"; }

# --- utilities --------------------------------------------------------------

require_file() {
    local path="$1"; local hint="$2"
    if [ ! -e "$path" ]; then
        echo "ERROR: required file missing: $path" >&2
        echo "       $hint" >&2
        exit 1
    fi
}

echo_run() {
    echo "+ $*"
    "$@"
}

print_header() {
    echo "=========================================="
    echo "$*"
    echo "=========================================="
}

ensure_at_project_root() {
    if [ "$PWD" != "$PROJECT_ROOT" ]; then
        echo "ERROR: run this from $PROJECT_ROOT (currently in $PWD)" >&2
        exit 1
    fi
}

# parse_iteration_args "$@"
#
# Two modes:
#   1. Single target  : positional args are the target's columns, e.g.
#                       "01_prepare_target.sh 7ox1_sanity /path/to.fasta"
#                       → ITER_LINES=( "7ox1_sanity<TAB>/path/to.fasta" )
#   2. Batch from file: "--from-file targets.tsv"
#                       → ITER_LINES is one element per non-blank, non-comment
#                         line of the file (tab-separated as in the file)
#
# Targets file format (tab- or whitespace-separated):
#   # comments and blank lines are ignored
#   target_id   [col2]   [col3]   ...
# Each wrapper knows which columns it expects (col1 is always the TARGET id).
#
# After the call, iterate with:
#   for line in "${ITER_LINES[@]}"; do
#       TARGET=$(printf '%s\n' "$line" | awk '{print $1}')
#       EXTRA=$(printf  '%s\n' "$line" | awk '{print $2}')
#       ...
#   done
parse_iteration_args() {
    ITER_LINES=()
    if [ "${1:-}" = "--from-file" ]; then
        local file="${2:-}"
        if [ -z "$file" ]; then
            echo "ERROR: --from-file requires a path to a targets file" >&2
            exit 1
        fi
        if [ ! -f "$file" ]; then
            echo "ERROR: targets file not found: $file" >&2
            exit 1
        fi
        # Strip comments (everything from '#' to end of line) and skip blank lines.
        local line stripped
        while IFS= read -r line || [ -n "$line" ]; do
            stripped="${line%%#*}"
            # rtrim
            stripped="${stripped%"${stripped##*[![:space:]]}"}"
            [ -z "$stripped" ] && continue
            ITER_LINES+=("$stripped")
        done < "$file"
        if [ "${#ITER_LINES[@]}" -eq 0 ]; then
            echo "ERROR: targets file has no usable rows: $file" >&2
            exit 1
        fi
    else
        # Single-target mode: join all positional args with tabs.
        local joined=""
        local first=1
        for a in "$@"; do
            if [ $first -eq 1 ]; then joined="$a"; first=0
            else joined="${joined}	$a"
            fi
        done
        ITER_LINES=("$joined")
    fi
}
