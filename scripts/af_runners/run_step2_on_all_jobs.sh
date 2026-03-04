#!/bin/bash

# Script to run step2_run_on_cpu_cluster_cinder.sh for all JSON files recursively in a folder
# Usage: ./run_step2_on_all_jobs.sh <jobs_folder> <output_dir>

set -e  # Exit on error

# Path to the step2 script
STEP2_SCRIPT="/cs/labs/dina/lotemtzur/MSAproject/scripts/step2_run_on_cpu_cluster_cinder.sh"

# Function to display usage
usage() {
    cat << EOF
Usage: $0 <jobs_folder> <output_dir>

Recursively find all .json files in the specified folder and run
step2_run_on_cpu_cluster_cinder.sh for each one.

Arguments:
  <jobs_folder>    Directory to search for .json files (recursive)
  <output_dir>     Output directory for results

Examples:
  # Process all JSON files in a directory
  $0 /path/to/jobs /path/to/output

  # Process JSON files in current directory
  $0 . ./output

EOF
    exit 1
}

# Check if help is requested
if [ "$1" == "-h" ] || [ "$1" == "--help" ]; then
    usage
fi

# Validate arguments
if [ $# -ne 2 ]; then
    echo "Error: Missing required arguments."
    echo ""
    usage
fi

JOBS_FOLDER="$1"
OUTPUT_DIR="$2"

# Validate jobs folder exists
if [ ! -d "$JOBS_FOLDER" ]; then
    echo "Error: Jobs folder does not exist: $JOBS_FOLDER"
    exit 1
fi

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

# Validate step2 script exists
if [ ! -f "$STEP2_SCRIPT" ]; then
    echo "Error: step2 script not found: $STEP2_SCRIPT"
    exit 1
fi

# Make sure step2 script is executable
chmod +x "$STEP2_SCRIPT"

# Find all JSON files recursively
echo "=========================================="
echo "Step2 Batch Processor"
echo "=========================================="
echo "Jobs folder:   $JOBS_FOLDER"
echo "Output dir:    $OUTPUT_DIR"
echo "Step2 script:  $STEP2_SCRIPT"
echo "=========================================="
echo ""

# Count JSON files
JSON_COUNT=$(find "$JOBS_FOLDER" -type f -name "*.json" | wc -l)

if [ $JSON_COUNT -eq 0 ]; then
    echo "Warning: No .json files found in: $JOBS_FOLDER"
    exit 0
fi

echo "Found $JSON_COUNT .json file(s) to process"
echo ""

# Process each JSON file
PROCESSED=0
FAILED=0
SKIPPED=0

while IFS= read -r -d '' json_file; do
    echo "Processing: $json_file"
    
    # Check if file is readable
    if [ ! -r "$json_file" ]; then
        echo "  ⚠ Skipped: File not readable"
        SKIPPED=$((SKIPPED + 1))
        echo ""
        continue
    fi
    
    # Run step2 script
    echo "running sbatch --killable --requeue $STEP2_SCRIPT $json_file $OUTPUT_DIR"
    if sbatch --killable --requeue "$STEP2_SCRIPT" "$json_file" "$OUTPUT_DIR"; then
        PROCESSED=$((PROCESSED + 1))
        echo "  ✓ Success"
    else
        FAILED=$((FAILED + 1))
        echo "  ✗ Failed"
    fi
    
    echo ""
done < <(find "$JOBS_FOLDER" -type f -name "*.json" -print0)

# Summary
echo "=========================================="
echo "Processing complete"
echo "=========================================="
echo "Total JSON files: $JSON_COUNT"
echo "Successfully processed: $PROCESSED"
echo "Failed: $FAILED"
echo "Skipped: $SKIPPED"
echo "=========================================="

if [ $FAILED -gt 0 ]; then
    exit 1
fi

exit 0
