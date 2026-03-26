#!/bin/bash
# Download biological assemblies (mmCIF) or entry FASTAs for all PDB IDs in a CSV.
#
# Usage:
#   ./download_assemblies.sh --csv path/to/interface_nanobodies_only.csv --out out_dir [--type cif|fasta]
#     --type: cif (default, assembly1 mmCIF) or fasta (entry FASTA)
#
# Examples:
#   # Download assembly1 mmCIFs
#   ./download_assemblies.sh --csv data/interface_nanobodies_only.csv --out data/nanobody_assemblies --type cif
#   # Download entry-level FASTA sequences
#   ./download_assemblies.sh --csv data/interface_nanobodies_only.csv --out data/nanobody_fastas --type fasta

set -euo pipefail

CSV_PATH=""
OUT_DIR=""
TYPE="cif"  # cif (assembly1 mmCIF) or fasta (entry FASTA)

while [[ $# -gt 0 ]]; do
  case "$1" in
    --csv)
      CSV_PATH="$2"
      shift 2
      ;;
    --out)
      OUT_DIR="$2"
      shift 2
      ;;
    --type)
      TYPE="$2"
      shift 2
      ;;
    -*)
      echo "Unknown option: $1" >&2
      echo "Usage: $0 --csv file.csv --out out_dir [--type cif|fasta]" >&2
      exit 1
      ;;
    *)
      # Ignore bare positional args to keep interface simple
      shift
      ;;
  esac
done

if [[ -z "$CSV_PATH" || -z "$OUT_DIR" ]]; then
  echo "Usage: $0 --csv file.csv --out out_dir [--type cif|fasta]" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

# Extract unique pdb_id values, skip header
pdb_ids=$(tail -n +2 "$CSV_PATH" | cut -d',' -f1 | sort -u)

for pdb_id in $pdb_ids; do
  # pdb_id looks like 8tuz-assembly1 → we want just 8tuz
  pdb_code="${pdb_id%%-*}"

  # Normalize to upper case (RCSB IDs are uppercase)
  pdb_code_upper=$(printf '%s' "$pdb_code" | tr '[:lower:]' '[:upper:]')

  case "$TYPE" in
    cif)
      # Biological assembly 1 as mmCIF
      url="https://files.rcsb.org/download/${pdb_code_upper}-assembly1.cif.gz"
      out_file="${OUT_DIR}/${pdb_code_upper}-assembly1.cif.gz"
      label="${pdb_code_upper}-assembly1.cif.gz"
      ;;
    fasta)
      # Entry-level FASTA (all chains). RCSB path: /fasta/entry/<PDBID>
      url="https://www.rcsb.org/fasta/entry/${pdb_code_upper}"
      out_file="${OUT_DIR}/${pdb_code_upper}.fasta"
      label="${pdb_code_upper}.fasta"
      ;;
    *)
      echo "ERROR: unknown type '$TYPE' (expected 'cif' or 'fasta')" >&2
      exit 1
      ;;
  esac

  echo "Downloading ${label} from ${url} ..."
  if ! wget -q -nc -O "$out_file" "$url"; then
    echo "  WARNING: failed to download ${label}" >&2
  fi
done

echo "Done. Files are in: $OUT_DIR"