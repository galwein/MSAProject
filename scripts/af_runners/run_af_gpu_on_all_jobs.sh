#!/bin/bash

# Script to run AlphaFold GPU inference on all job folders
# Each subfolder should contain one JSON job file
# Usage: ./run_af_gpu_on_all_jobs.sh -i <jobs_folder> -o <output_dir> -d <db_dir> [-s <script_path>]

set -e  # Exit on error

# Set umask for group write permissions
umask 003

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Default values
DEFAULT_AF_SCRIPT="${SCRIPT_DIR}/../../run_af_on_gpu.sh"
DEFAULT_DB_DIR="/cs/usr/bshor/sci/installations/af3_variations/deepmind/localalphafold3/databases"

AF_SCRIPT=""
JOBS_FOLDER=""
OUTPUT_DIR=""
DB_DIR=""
DRY_RUN=false

# Function to display usage
usage() {
    cat << EOF
Usage: $0 -i <jobs_folder> -o <output_dir> [-d <db_dir>] [-s <script_path>] [--dry-run]

Run AlphaFold GPU inference on all job folders recursively.
Each subfolder should contain one JSON job file.

Required arguments:
  -i <jobs_folder>      Root folder containing job subfolders (each with a .json file)
  -o <output_dir>       Output directory for AlphaFold results

Optional arguments:
  -d <db_dir>           AlphaFold database directory
                        (default: $DEFAULT_DB_DIR)
  -s <script_path>      Path to the AlphaFold GPU script
                        (default: $DEFAULT_AF_SCRIPT)
  --dry-run             Show what would be executed without actually running
  -h, --help            Display this help message

Examples:
  # Run on all job folders with default settings
  $0 -i /path/to/jobs -o /path/to/output

  # Run with custom database directory
  $0 -i /path/to/jobs -o /path/to/output -d /path/to/databases

  # Dry run to see commands without executing
  $0 -i /path/to/jobs -o /path/to/output --dry-run

EOF
    exit 1
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -i)
            JOBS_FOLDER="$2"
            shift 2
            ;;
        -o)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        -d)
            DB_DIR="$2"
            shift 2
            ;;
        -s)
            AF_SCRIPT="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        -h|--help)
            usage
            ;;
        *)
            echo "Error: Unknown option: $1" >&2
            usage
            ;;
    esac
done

# Set defaults if not provided
AF_SCRIPT="${AF_SCRIPT:-$DEFAULT_AF_SCRIPT}"
DB_DIR="${DB_DIR:-$DEFAULT_DB_DIR}"

# Validate required arguments
if [ -z "$JOBS_FOLDER" ] || [ -z "$OUTPUT_DIR" ]; then
    echo "Error: Missing required arguments."
    echo ""
    usage
fi

# Validate jobs folder exists
if [ ! -d "$JOBS_FOLDER" ]; then
    echo "Error: Jobs folder does not exist: $JOBS_FOLDER"
    exit 1
fi

# Validate AF script exists
if [ ! -f "$AF_SCRIPT" ]; then
    echo "Error: AlphaFold GPU script not found: $AF_SCRIPT"
    exit 1
fi

# Create output directory if it doesn't exist
mkdir -p "$OUTPUT_DIR"

# Make sure AF script is executable
chmod +x "$AF_SCRIPT"

echo "=========================================="
echo "AlphaFold GPU Batch Processor"
echo "=========================================="
echo "Jobs folder:    $JOBS_FOLDER"
echo "Output dir:     $OUTPUT_DIR"
echo "Database dir:   $DB_DIR"
echo "AF script:      $AF_SCRIPT"
echo "Dry run:        $DRY_RUN"
echo "=========================================="
echo ""

# Find all directories containing JSON files
# We look for directories that have at least one .json file
JOB_DIRS=()
while IFS= read -r -d '' json_file; do
    job_dir=$(dirname "$json_file")
    # Add to array if not already present
    if [[ ! " ${JOB_DIRS[*]} " =~ " ${job_dir} " ]]; then
        JOB_DIRS+=("$job_dir")
    fi
done < <(find "$JOBS_FOLDER" -type f -name "*.json" -print0)

JOB_COUNT=${#JOB_DIRS[@]}

if [ $JOB_COUNT -eq 0 ]; then
    echo "Warning: No job folders with .json files found in: $JOBS_FOLDER"
    exit 0
fi

echo "Found $JOB_COUNT job folder(s) to process"
echo ""

# Process each job folder
SUBMITTED=0
FAILED=0
SKIPPED=0

for job_dir in "${JOB_DIRS[@]}"; do
    # Get the job folder name for display
    job_name=$(basename "$job_dir")
    
    echo "Processing: $job_name"
    echo "  Input dir: $job_dir"
    
    # Count JSON files in directory (should be 1)
    json_count=$(find "$job_dir" -maxdepth 1 -type f -name "*.json" | wc -l)
    
    if [ "$json_count" -eq 0 ]; then
        echo "  ⚠ Skipped: No JSON file found"
        SKIPPED=$((SKIPPED + 1))
        echo ""
        continue
    fi
    
    if [ "$json_count" -gt 1 ]; then
        echo "  ⚠ Warning: Multiple JSON files found ($json_count), using first one"
    fi
    
    # Build the sbatch command
    SBATCH_CMD="sbatch --killable --requeue \"$AF_SCRIPT\" \"$job_dir\" \"$OUTPUT_DIR\" \"$DB_DIR\""
    
    if [ "$DRY_RUN" = true ]; then
        echo "  [DRY RUN] Would execute: $SBATCH_CMD"
        SUBMITTED=$((SUBMITTED + 1))
    else
        echo "  Executing: $SBATCH_CMD"
        if eval $SBATCH_CMD; then
            SUBMITTED=$((SUBMITTED + 1))
            echo "  ✓ Submitted"
        else
            FAILED=$((FAILED + 1))
            echo "  ✗ Failed to submit"
        fi
    fi
    
    echo ""
done

# Summary
echo "=========================================="
echo "Processing complete"
echo "=========================================="
echo "Total job folders: $JOB_COUNT"
if [ "$DRY_RUN" = true ]; then
    echo "Would submit: $SUBMITTED"
else
    echo "Successfully submitted: $SUBMITTED"
fi
echo "Failed: $FAILED"
echo "Skipped: $SKIPPED"
echo "=========================================="

if [ $FAILED -gt 0 ]; then
    exit 1
fi

exit 0
