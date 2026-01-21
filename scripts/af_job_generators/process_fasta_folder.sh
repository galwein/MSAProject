#!/bin/bash

# Script to process all FASTA files in a folder
# Creates AlphaFold3 jobs for each FASTA file using job_generator_from_fasta.py

set -e  # Exit on error

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JOB_GENERATOR="${SCRIPT_DIR}/job_generator_from_fasta.py"

# Default values
MODEL_SEEDS="1"
OUTPUT_DIR=""
FASTA_FOLDER=""

# Function to display usage
usage() {
    cat << EOF
Usage: $0 -i <fasta_folder> -o <output_dir> [-s <seeds>]

Process all FASTA files in a folder and generate AlphaFold3 jobs.

Required arguments:
  -i <fasta_folder>    Folder containing FASTA files (*.fasta, *.fa, *.faa)
  -o <output_dir>      Output directory for generated job files

Optional arguments:
  -s <seeds>           Model seeds (default: 1)
                       Examples: "1" or "1 2 3" or "1 2 3 4 5"
  -h                   Display this help message

Examples:
  # Process all FASTA files with default seed (1)
  $0 -i /path/to/fasta_files -o /path/to/output

  # Process with multiple seeds
  $0 -i /path/to/fasta_files -o /path/to/output -s "1 2 3 4 5"

EOF
    exit 1
}

# Parse command line arguments
while getopts "i:o:s:h" opt; do
    case $opt in
        i)
            FASTA_FOLDER="$OPTARG"
            ;;
        o)
            OUTPUT_DIR="$OPTARG"
            ;;
        s)
            MODEL_SEEDS="$OPTARG"
            ;;
        h)
            usage
            ;;
        \?)
            echo "Invalid option: -$OPTARG" >&2
            usage
            ;;
        :)
            echo "Option -$OPTARG requires an argument." >&2
            usage
            ;;
    esac
done

# Validate required arguments
if [ -z "$FASTA_FOLDER" ] || [ -z "$OUTPUT_DIR" ]; then
    echo "Error: Missing required arguments."
    echo ""
    usage
fi

# Validate input folder exists
if [ ! -d "$FASTA_FOLDER" ]; then
    echo "Error: FASTA folder does not exist: $FASTA_FOLDER"
    exit 1
fi

# Validate job generator script exists
if [ ! -f "$JOB_GENERATOR" ]; then
    echo "Error: Job generator script not found: $JOB_GENERATOR"
    exit 1
fi

# Make sure job generator is executable
chmod +x "$JOB_GENERATOR"

# Create output directory
mkdir -p "$OUTPUT_DIR"

# Convert seeds string to array for Python script
SEEDS_ARRAY=($MODEL_SEEDS)

echo "=========================================="
echo "FASTA Folder Job Generator"
echo "=========================================="
echo "Input folder:  $FASTA_FOLDER"
echo "Output folder: $OUTPUT_DIR"
echo "Model seeds:   $MODEL_SEEDS"
echo "=========================================="
echo ""

# Count FASTA files
FASTA_COUNT=0
for ext in fasta fa faa; do
    count=$(find "$FASTA_FOLDER" -maxdepth 1 -type f -name "*.${ext}" 2>/dev/null | wc -l)
    FASTA_COUNT=$((FASTA_COUNT + count))
done

if [ $FASTA_COUNT -eq 0 ]; then
    echo "Warning: No FASTA files (*.fasta, *.fa, *.faa) found in: $FASTA_FOLDER"
    exit 0
fi

echo "Found $FASTA_COUNT FASTA file(s) to process"
echo ""

# Process each FASTA file
PROCESSED=0
FAILED=0

for fasta_file in "$FASTA_FOLDER"/*.{fasta,fa,faa}; do
    # Skip if file doesn't exist (handles case where no files match pattern)
    [ -e "$fasta_file" ] || continue
    
    echo "Processing: $(basename "$fasta_file")"
    
    # Run job generator
    if python3 "$JOB_GENERATOR" "$fasta_file" "$OUTPUT_DIR" --model_seeds ${SEEDS_ARRAY[@]}; then
        PROCESSED=$((PROCESSED + 1))
        echo "  ✓ Success"
    else
        FAILED=$((FAILED + 1))
        echo "  ✗ Failed"
    fi
    
    echo ""
done

# Summary
echo "=========================================="
echo "Processing complete"
echo "=========================================="
echo "Total FASTA files: $FASTA_COUNT"
echo "Successfully processed: $PROCESSED"
echo "Failed: $FAILED"
echo "=========================================="

if [ $FAILED -gt 0 ]; then
    exit 1
fi

exit 0
