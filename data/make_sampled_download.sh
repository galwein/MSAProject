#!/usr/bin/env bash
# Extract every 10th line from bulk_download.sh into a new download script.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INPUT="$SCRIPT_DIR/bulk_download.sh"
OUTPUT="$SCRIPT_DIR/bulk_download_sampled.sh"

awk 'NR % 10 == 1' "$INPUT" > "$OUTPUT"
chmod +x "$OUTPUT"

echo "Created $OUTPUT with $(wc -l < "$OUTPUT") lines (every 10th from $(wc -l < "$INPUT"))"
