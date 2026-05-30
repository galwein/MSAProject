# _lib.sh — shared helpers for scripts/inference/*.sh
#
# Source this from each stage wrapper. Defines per-target paths and small
# utility functions. All wrappers MUST be run from the project root
# (/cs/labs/dina/lotemtzur/MSAproject) on cinder.

set -euo pipefail
umask 003

# Resolve project root from this file's location (scripts/inference/_lib.sh -> ../..)
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

# Pre-built artifacts every wrapper reuses
DB_SUFFIX="1984csv"                          # 130M-entry OAS camel DB
SEARCH_MODE="default"                        # MMseqs2 k=6 at s=7.5 (production)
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
