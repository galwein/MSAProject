#!/bin/bash
# setup_links.sh — create convenience symlinks inside scripts/inference/_links/
# so users can find every related script and the prebuilt DBs from one spot.
# Idempotent: re-running just refreshes the links.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

LINKS_DIR="$SCRIPT_DIR/_links"
mkdir -p "$LINKS_DIR"

mklink() {
    local target="$1"; local name="$2"
    if [ ! -e "$target" ]; then
        echo "  SKIP $name → $target (target missing)" >&2
        return
    fi
    ln -sfn "$target" "$LINKS_DIR/$name"
    echo "  $name → $target"
}

echo "Creating links in $LINKS_DIR ..."

# Pipeline script dirs (these are where every customisable knob lives)
mklink "$PROJECT_ROOT/scripts/preprocess"          preprocess
mklink "$PROJECT_ROOT/scripts/cdr_search"          cdr_search
mklink "$PROJECT_ROOT/scripts/msa_builder"         msa_builder
mklink "$PROJECT_ROOT/scripts/af_job_generators"   af_job_generators
mklink "$PROJECT_ROOT/scripts/af_runners"          af_runners
mklink "$PROJECT_ROOT/scripts/analysis"            analysis

# Prebuilt artifacts
mklink "$PROJECT_ROOT/mmseqs_cdr_db"               mmseqs_cdr_db
mklink "$PROJECT_ROOT/results"                     results

echo "Done."
