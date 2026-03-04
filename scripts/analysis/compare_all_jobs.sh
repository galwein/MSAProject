#!/bin/bash

# Script to compare AlphaFold3 metrics between two sets of job outputs
# Iterates over all matching jobs and generates comparison reports
#
# Usage: ./compare_all_jobs.sh -1 <output_dir_1> -2 <output_dir_2> -o <results_dir> [options]

set -e  # Exit on error

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPARE_SCRIPT="${SCRIPT_DIR}/compare_job_metrics.py"

# Default values
OUTPUT_DIR_1=""
OUTPUT_DIR_2=""
RESULTS_DIR=""
LABEL1="Condition1"
LABEL2="Condition2"
GENERATE_SUMMARY=true

# Function to display usage
usage() {
    cat << EOF
Usage: $0 -1 <output_dir_1> -2 <output_dir_2> -o <results_dir> [options]

Compare AlphaFold3 prediction metrics between two sets of job outputs.
Jobs are matched by name between the two directories.

Required arguments:
  -1 <output_dir_1>     First AF3 output directory (e.g., big database results)
  -2 <output_dir_2>     Second AF3 output directory (e.g., small database results)
  -o <results_dir>      Directory to save comparison results

Optional arguments:
  --label1 <label>      Label for first condition (default: Condition1)
  --label2 <label>      Label for second condition (default: Condition2)
  --no-summary          Skip generating aggregate summary
  -h, --help            Display this help message

Examples:
  # Compare big vs small database results
  $0 -1 /path/to/bigdb_output -2 /path/to/smalldb_output -o /path/to/comparisons \\
     --label1 "Big DB" --label2 "Small DB"

  # Quick comparison without summary
  $0 -1 ./output_full -2 ./output_minimal -o ./comparison_results --no-summary

EOF
    exit 1
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -1)
            OUTPUT_DIR_1="$2"
            shift 2
            ;;
        -2)
            OUTPUT_DIR_2="$2"
            shift 2
            ;;
        -o)
            RESULTS_DIR="$2"
            shift 2
            ;;
        --label1)
            LABEL1="$2"
            shift 2
            ;;
        --label2)
            LABEL2="$2"
            shift 2
            ;;
        --no-summary)
            GENERATE_SUMMARY=false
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

# Validate required arguments
if [ -z "$OUTPUT_DIR_1" ] || [ -z "$OUTPUT_DIR_2" ] || [ -z "$RESULTS_DIR" ]; then
    echo "Error: Missing required arguments."
    echo ""
    usage
fi

# Validate directories exist
if [ ! -d "$OUTPUT_DIR_1" ]; then
    echo "Error: Directory not found: $OUTPUT_DIR_1"
    exit 1
fi

if [ ! -d "$OUTPUT_DIR_2" ]; then
    echo "Error: Directory not found: $OUTPUT_DIR_2"
    exit 1
fi

# Validate comparison script exists
if [ ! -f "$COMPARE_SCRIPT" ]; then
    echo "Error: Comparison script not found: $COMPARE_SCRIPT"
    exit 1
fi

# Create results directory
mkdir -p "$RESULTS_DIR"

echo "=========================================="
echo "AlphaFold3 Batch Comparison"
echo "=========================================="
echo "Condition 1 ($LABEL1): $OUTPUT_DIR_1"
echo "Condition 2 ($LABEL2): $OUTPUT_DIR_2"
echo "Results dir: $RESULTS_DIR"
echo "=========================================="
echo ""

# Find all job directories in the first output directory
# (directories containing summary confidence files)
JOB_NAMES=()
for job_dir in "$OUTPUT_DIR_1"/*/; do
    if [ -d "$job_dir" ]; then
        job_name=$(basename "$job_dir")
        # Check if it has summary confidence files or ranking_scores.csv
        # Supports: *_summary_confidences.json, *_summary_confidences_*.json, or *_ranking_scores.csv
        if ls "$job_dir"/*_summary_confidences*.json 1>/dev/null 2>&1 || \
           ls "$job_dir"/*_ranking_scores.csv 1>/dev/null 2>&1; then
            JOB_NAMES+=("$job_name")
        fi
    fi
done

JOB_COUNT=${#JOB_NAMES[@]}

if [ $JOB_COUNT -eq 0 ]; then
    echo "Warning: No valid job directories found in: $OUTPUT_DIR_1"
    exit 0
fi

echo "Found $JOB_COUNT job(s) to compare"
echo ""

# Process each job
COMPARED=0
SKIPPED=0
FAILED=0

# CSV file to collect all comparison results
SUMMARY_CSV="$RESULTS_DIR/all_comparisons.csv"
FIRST_JOB=true

for job_name in "${JOB_NAMES[@]}"; do
    job_dir_1="$OUTPUT_DIR_1/$job_name"
    job_dir_2="$OUTPUT_DIR_2/$job_name"
    
    echo "Processing: $job_name"
    
    # Check if matching job exists in second directory
    if [ ! -d "$job_dir_2" ]; then
        echo "  ⚠ Skipped: No matching job in $LABEL2"
        SKIPPED=$((SKIPPED + 1))
        echo ""
        continue
    fi
    
    # Check if second job has results
    if ! ls "$job_dir_2"/*_summary_confidences*.json 1>/dev/null 2>&1 && \
       ! ls "$job_dir_2"/*_ranking_scores.csv 1>/dev/null 2>&1; then
        echo "  ⚠ Skipped: No results in $LABEL2"
        SKIPPED=$((SKIPPED + 1))
        echo ""
        continue
    fi
    
    # Run comparison - output to temp CSV
    temp_csv="$RESULTS_DIR/.temp_${job_name}.csv"
    
    if python3 "$COMPARE_SCRIPT" "$job_dir_1" "$job_dir_2" \
        --label1 "$LABEL1" --label2 "$LABEL2" \
        -o "$temp_csv" -f csv -q; then
        
        COMPARED=$((COMPARED + 1))
        echo "  ✓ Compared successfully"
        
        # Append to summary CSV
        if [ "$FIRST_JOB" = true ]; then
            # First job: include header
            cat "$temp_csv" > "$SUMMARY_CSV"
            FIRST_JOB=false
        else
            # Subsequent jobs: skip header line
            tail -n +2 "$temp_csv" >> "$SUMMARY_CSV"
        fi
        
        # Clean up temp file
        rm -f "$temp_csv"
    else
        FAILED=$((FAILED + 1))
        echo "  ✗ Failed"
        rm -f "$temp_csv"
    fi
    
    echo ""
done

# Generate aggregate summary if requested
if [ "$GENERATE_SUMMARY" = true ] && [ $COMPARED -gt 0 ]; then
    echo "Generating aggregate summary..."
    
    AGGREGATE_SCRIPT="$RESULTS_DIR/.generate_aggregate_summary.py"
    
    # Create a temporary Python script for aggregation
    cat > "$AGGREGATE_SCRIPT" << 'PYTHON_SCRIPT'
#!/usr/bin/env python3
"""Generate aggregate summary from all job comparisons CSV."""

import csv
import sys
import statistics

def main():
    if len(sys.argv) < 4:
        print("Usage: python generate_aggregate_summary.py <summary_csv> <output_csv> <label1> <label2>")
        return 1
    
    summary_file = sys.argv[1]
    output_file = sys.argv[2]
    label1 = sys.argv[3] if len(sys.argv) > 3 else "Condition1"
    label2 = sys.argv[4] if len(sys.argv) > 4 else "Condition2"
    
    # Read all comparisons from CSV
    rows = []
    with open(summary_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    
    if not rows:
        print("No comparisons found")
        return 1
    
    # Collect differences for each metric
    metrics = ['iptm', 'ptm', 'plddt', 'ranking_score']
    differences = {m: [] for m in metrics}
    
    for row in rows:
        for metric in metrics:
            diff_key = f'{metric}_diff_mean'
            if diff_key in row and row[diff_key] and row[diff_key] != '':
                try:
                    differences[metric].append(float(row[diff_key]))
                except ValueError:
                    pass
    
    print("=" * 70)
    print(f"AGGREGATE SUMMARY: {label1} vs {label2}")
    print(f"Number of jobs compared: {len(rows)}")
    print("=" * 70)
    print()
    print(f"Mean Differences ({label2} - {label1}):")
    print("-" * 70)
    print(f"{'Metric':<15} {'Mean Diff':>12} {'Std':>10} {'Min':>10} {'Max':>10} {'Winner':>15}")
    print("-" * 70)
    
    # Prepare aggregate CSV data
    agg_rows = []
    
    for metric in metrics:
        diffs = differences[metric]
        if diffs:
            mean_diff = statistics.mean(diffs)
            std_diff = statistics.stdev(diffs) if len(diffs) > 1 else 0
            min_diff = min(diffs)
            max_diff = max(diffs)
            
            # Count how often each condition wins
            wins_2 = sum(1 for d in diffs if d > 0)
            wins_1 = sum(1 for d in diffs if d < 0)
            ties = sum(1 for d in diffs if d == 0)
            
            if wins_2 > wins_1:
                winner = f"{label2} ({wins_2}/{len(diffs)})"
            elif wins_1 > wins_2:
                winner = f"{label1} ({wins_1}/{len(diffs)})"
            else:
                winner = "Tie"
            
            sign = "+" if mean_diff > 0 else ""
            print(f"{metric:<15} {sign}{mean_diff:>11.4f} {std_diff:>10.4f} {min_diff:>10.4f} {max_diff:>10.4f} {winner:>15}")
            
            agg_rows.append({
                'metric': metric,
                'mean_diff': mean_diff,
                'std_diff': std_diff,
                'min_diff': min_diff,
                'max_diff': max_diff,
                f'{label1}_wins': wins_1,
                f'{label2}_wins': wins_2,
                'ties': ties,
                'num_jobs': len(diffs),
            })
    
    print("-" * 70)
    print()
    print("Interpretation:")
    print(f"  Positive diff = {label2} is better")
    print(f"  Negative diff = {label1} is better")
    print()
    
    # Write aggregate CSV
    if agg_rows:
        fieldnames = ['metric', 'mean_diff', 'std_diff', 'min_diff', 'max_diff', 
                      f'{label1}_wins', f'{label2}_wins', 'ties', 'num_jobs']
        with open(output_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(agg_rows)
        
        print(f"Aggregate results saved to: {output_file}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
PYTHON_SCRIPT

    AGGREGATE_OUTPUT="$RESULTS_DIR/aggregate_summary.csv"
    python3 "$AGGREGATE_SCRIPT" "$SUMMARY_CSV" "$AGGREGATE_OUTPUT" "$LABEL1" "$LABEL2"
    
    # Clean up temporary script
    rm "$AGGREGATE_SCRIPT"
    
    echo ""
fi

# Final summary
echo "=========================================="
echo "Batch Comparison Complete"
echo "=========================================="
echo "Total jobs found: $JOB_COUNT"
echo "Successfully compared: $COMPARED"
echo "Skipped (no match): $SKIPPED"
echo "Failed: $FAILED"
echo ""
echo "Results saved to: $RESULTS_DIR"
echo "  - All comparisons: all_comparisons.csv"
if [ "$GENERATE_SUMMARY" = true ]; then
    echo "  - Aggregate summary: aggregate_summary.csv"
fi
echo "=========================================="

if [ $FAILED -gt 0 ]; then
    exit 1
fi

exit 0
