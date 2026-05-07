#!/bin/bash
# Run all graph-generating R scripts
# Usage: cd graphs && bash run_all.sh

set -e

echo "=== Generating all presentation graphs ==="
echo ""

for script in 01_*.R 02_*.R 03_*.R 04_*.R 05_*.R 06_*.R 07_*.R 08_*.R 09_*.R; do
  echo "--- Running $script ---"
  Rscript "$script"
  echo ""
done

echo "=== All graphs generated! ==="
echo "PDF and PNG files are in graphs/"
ls -la *.pdf *.png 2>/dev/null
