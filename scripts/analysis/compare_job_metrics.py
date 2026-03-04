#!/usr/bin/env python3
"""
Compare AlphaFold3 prediction metrics between two runs of the same job.

This script compares confidence metrics (ipTM, pTM, pLDDT) between two AlphaFold3
output directories for the same antibody/protein, typically to assess the impact
of different MSA databases or other parameters.

Usage:
    python compare_job_metrics.py <job_dir_1> <job_dir_2> [--output <output_file>] [--label1 <label>] [--label2 <label>]

Output:
    JSON file with comparison metrics and/or printed summary
"""

import json
import csv
import argparse
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import statistics


def find_summary_confidence_files(job_dir: str) -> List[Path]:
    """Find all summary confidence JSON files in a job directory."""
    job_path = Path(job_dir)
    
    # AlphaFold3 output structure:
    # Option 1: Single summary file at top level: *_summary_confidences.json
    # Option 2: Per-sample files: *_summary_confidences_*.json
    # Option 3: Summary files in seed-*_sample-* subdirectories
    
    summary_files = []
    
    # First, check for single top-level summary file
    top_level = list(job_path.glob("*_summary_confidences.json"))
    if top_level:
        summary_files.extend(top_level)
    
    # Also check for numbered pattern (older format)
    numbered = list(job_path.glob("*_summary_confidences_*.json"))
    summary_files.extend(numbered)
    
    # Check in seed-*_sample-* subdirectories
    sample_dirs = sorted(job_path.glob("seed-*_sample-*"))
    for sample_dir in sample_dirs:
        sample_summaries = list(sample_dir.glob("*_summary_confidences*.json"))
        summary_files.extend(sample_summaries)
    
    # Deduplicate and sort
    summary_files = sorted(set(summary_files))
    
    return summary_files


def find_full_confidence_files(job_dir: str) -> List[Path]:
    """Find all full confidence JSON files (for pLDDT) in a job directory."""
    job_path = Path(job_dir)
    
    conf_files = []
    
    # Check for top-level confidence file: *_confidences.json (not summary)
    top_level = [f for f in job_path.glob("*_confidences.json") 
                 if "summary" not in f.name]
    conf_files.extend(top_level)
    
    # Check for numbered pattern: *_confidences_*.json
    numbered = [f for f in job_path.glob("*_confidences_*.json") 
                if "summary" not in f.name]
    conf_files.extend(numbered)
    
    # Check in seed-*_sample-* subdirectories
    sample_dirs = sorted(job_path.glob("seed-*_sample-*"))
    for sample_dir in sample_dirs:
        sample_confs = [f for f in sample_dir.glob("*_confidences*.json")
                        if "summary" not in f.name]
        conf_files.extend(sample_confs)
    
    # Deduplicate and sort
    conf_files = sorted(set(conf_files))
    
    return conf_files


def find_sample_directories(job_dir: str) -> List[Path]:
    """Find seed-*_sample-* subdirectories."""
    job_path = Path(job_dir)
    return sorted(job_path.glob("seed-*_sample-*"))


def extract_metrics_from_summary(summary_file: Path) -> Dict:
    """Extract metrics from a summary confidence file."""
    with open(summary_file, 'r') as f:
        data = json.load(f)
    
    metrics = {
        'file': str(summary_file.name),
        'iptm': data.get('iptm'),
        'ptm': data.get('ptm'),
        'ranking_score': data.get('ranking_score'),
        'fraction_disordered': data.get('fraction_disordered'),
    }
    
    # Handle different AF3 output formats
    if metrics['iptm'] is None and 'interface_ptm' in data:
        metrics['iptm'] = data['interface_ptm']
    
    return metrics


def extract_plddt_from_confidence(conf_file: Path) -> Optional[Dict]:
    """Extract pLDDT statistics from a full confidence file."""
    try:
        with open(conf_file, 'r') as f:
            data = json.load(f)
        
        # pLDDT is typically stored as 'atom_plddts' or 'plddt'
        plddt_values = data.get('atom_plddts') or data.get('plddt') or data.get('plddts')
        
        if plddt_values and len(plddt_values) > 0:
            return {
                'file': str(conf_file.name),
                'plddt_mean': statistics.mean(plddt_values),
                'plddt_median': statistics.median(plddt_values),
                'plddt_min': min(plddt_values),
                'plddt_max': max(plddt_values),
                'plddt_std': statistics.stdev(plddt_values) if len(plddt_values) > 1 else 0,
                'num_residues': len(plddt_values),
            }
    except Exception as e:
        print(f"Warning: Could not extract pLDDT from {conf_file}: {e}", file=sys.stderr)
    
    return None


def parse_ranking_scores_csv(job_dir: str) -> Optional[List[Dict]]:
    """Parse the ranking_scores.csv file if it exists."""
    job_path = Path(job_dir)
    csv_files = list(job_path.glob("*_ranking_scores.csv"))
    
    if not csv_files:
        return None
    
    samples = []
    try:
        with open(csv_files[0], 'r') as f:
            lines = f.readlines()
            if len(lines) < 2:
                return None
            
            # Parse header
            header = lines[0].strip().split(',')
            
            # Parse data rows
            for line in lines[1:]:
                if line.strip():
                    values = line.strip().split(',')
                    sample = {}
                    for i, col in enumerate(header):
                        if i < len(values):
                            try:
                                sample[col] = float(values[i])
                            except ValueError:
                                sample[col] = values[i]
                    samples.append(sample)
    except Exception as e:
        print(f"Warning: Could not parse ranking_scores.csv: {e}", file=sys.stderr)
        return None
    
    return samples if samples else None


def get_summary_confidences(job_dir: str) -> Optional[Dict]:
    """Get iptm and ptm from the summary_confidences.json file."""
    job_path = Path(job_dir)
    summary_files = list(job_path.glob("*_summary_confidences.json"))
    
    if not summary_files:
        return None
    
    try:
        with open(summary_files[0], 'r') as f:
            data = json.load(f)
        
        result = {
            'ptm': data.get('ptm'),
            'iptm': data.get('iptm'),
            'fraction_disordered': data.get('fraction_disordered'),
            'has_clash': data.get('has_clash'),
        }
        
        # If iptm is null, try to get from chain_pair_iptm
        # chain_pair_iptm is a matrix; for H-L pairs, take the off-diagonal value
        if result['iptm'] is None and 'chain_pair_iptm' in data:
            chain_pair_iptm = data['chain_pair_iptm']
            if chain_pair_iptm and len(chain_pair_iptm) > 0:
                # For 2-chain systems (H+L), the matrix is 2x2
                # The interface score is the off-diagonal element
                if len(chain_pair_iptm) == 1 and len(chain_pair_iptm[0]) == 1:
                    # Single value matrix - use it
                    val = chain_pair_iptm[0][0]
                    if val is not None:
                        result['iptm'] = val
                        result['iptm_source'] = 'chain_pair_iptm'
                elif len(chain_pair_iptm) >= 2:
                    # Multi-chain: average the off-diagonal elements
                    off_diag_values = []
                    for i in range(len(chain_pair_iptm)):
                        for j in range(len(chain_pair_iptm[i])):
                            if i != j and chain_pair_iptm[i][j] is not None:
                                off_diag_values.append(chain_pair_iptm[i][j])
                    if off_diag_values:
                        result['iptm'] = statistics.mean(off_diag_values)
                        result['iptm_source'] = 'chain_pair_iptm_avg'
        
        return result
    except Exception as e:
        print(f"Warning: Could not parse summary_confidences.json: {e}", file=sys.stderr)
        return None


def get_job_metrics(job_dir: str) -> Dict:
    """Get all metrics from a job directory."""
    job_path = Path(job_dir)
    
    summary_files = find_summary_confidence_files(job_dir)
    conf_files = find_full_confidence_files(job_dir)
    sample_dirs = find_sample_directories(job_dir)
    
    # Try to get metrics from ranking_scores.csv first (most reliable)
    ranking_data = parse_ranking_scores_csv(job_dir)
    
    samples = []
    
    # Get summary confidences (for iptm and ptm)
    summary_conf = get_summary_confidences(job_dir)
    
    if ranking_data and len(ranking_data) > 0:
        # Use ranking_scores.csv as primary source, supplement with summary_confidences
        for i, row in enumerate(ranking_data):
            sample_metrics = {
                'sample_idx': i,
                'iptm': row.get('iptm'),
                'ptm': row.get('ptm'),
                'ranking_score': row.get('ranking_score'),
                'seed': row.get('seed'),
                'sample': row.get('sample'),
            }
            
            # If iptm/ptm not in CSV, get from summary_confidences.json
            if summary_conf:
                if sample_metrics.get('iptm') is None:
                    sample_metrics['iptm'] = summary_conf.get('iptm')
                if sample_metrics.get('ptm') is None:
                    sample_metrics['ptm'] = summary_conf.get('ptm')
            
            # Try to get pLDDT from confidence files
            if i < len(conf_files):
                plddt_metrics = extract_plddt_from_confidence(conf_files[i])
                if plddt_metrics:
                    sample_metrics.update(plddt_metrics)
            
            samples.append(sample_metrics)
    
    elif summary_files:
        # Fall back to summary confidence files
        for i, summary_file in enumerate(summary_files):
            sample_metrics = extract_metrics_from_summary(summary_file)
            sample_metrics['sample_idx'] = i
            
            # Try to find matching full confidence file for pLDDT
            if i < len(conf_files):
                plddt_metrics = extract_plddt_from_confidence(conf_files[i])
                if plddt_metrics:
                    sample_metrics.update(plddt_metrics)
            
            samples.append(sample_metrics)
    
    elif sample_dirs:
        # Try to extract from sample directories
        for i, sample_dir in enumerate(sample_dirs):
            sample_metrics = {'sample_idx': i, 'sample_dir': str(sample_dir.name)}
            
            # Look for confidence files in sample directory
            sample_summaries = list(sample_dir.glob("*_summary_confidences*.json"))
            if sample_summaries:
                metrics = extract_metrics_from_summary(sample_summaries[0])
                sample_metrics.update(metrics)
            
            sample_confs = [f for f in sample_dir.glob("*_confidences*.json")
                           if "summary" not in f.name]
            if sample_confs:
                plddt_metrics = extract_plddt_from_confidence(sample_confs[0])
                if plddt_metrics:
                    sample_metrics.update(plddt_metrics)
            
            samples.append(sample_metrics)
    
    if not samples:
        raise ValueError(f"No metrics found in {job_dir}. "
                        f"Expected ranking_scores.csv, *_summary_confidences.json, "
                        f"or seed-*_sample-* directories.")
    
    # Compute aggregate statistics
    iptm_values = [s['iptm'] for s in samples if s.get('iptm') is not None]
    ptm_values = [s['ptm'] for s in samples if s.get('ptm') is not None]
    plddt_values = [s['plddt_mean'] for s in samples if s.get('plddt_mean') is not None]
    ranking_values = [s['ranking_score'] for s in samples if s.get('ranking_score') is not None]
    
    result = {
        'job_dir': str(job_dir),
        'num_samples': len(samples),
        'samples': samples,
        'aggregate': {}
    }
    
    if iptm_values:
        result['aggregate']['iptm'] = {
            'mean': statistics.mean(iptm_values),
            'std': statistics.stdev(iptm_values) if len(iptm_values) > 1 else 0,
            'min': min(iptm_values),
            'max': max(iptm_values),
            'best': max(iptm_values),
        }
    
    if ptm_values:
        result['aggregate']['ptm'] = {
            'mean': statistics.mean(ptm_values),
            'std': statistics.stdev(ptm_values) if len(ptm_values) > 1 else 0,
            'min': min(ptm_values),
            'max': max(ptm_values),
            'best': max(ptm_values),
        }
    
    if plddt_values:
        result['aggregate']['plddt'] = {
            'mean': statistics.mean(plddt_values),
            'std': statistics.stdev(plddt_values) if len(plddt_values) > 1 else 0,
            'min': min(plddt_values),
            'max': max(plddt_values),
            'best': max(plddt_values),
        }
    
    if ranking_values:
        result['aggregate']['ranking_score'] = {
            'mean': statistics.mean(ranking_values),
            'std': statistics.stdev(ranking_values) if len(ranking_values) > 1 else 0,
            'min': min(ranking_values),
            'max': max(ranking_values),
            'best': max(ranking_values),
        }
    
    # Find best sample (by ranking_score or iptm)
    if ranking_values:
        best_idx = max(range(len(samples)), 
                       key=lambda i: samples[i].get('ranking_score', 0) or 0)
    elif iptm_values:
        best_idx = max(range(len(samples)), 
                       key=lambda i: samples[i].get('iptm', 0) or 0)
    else:
        best_idx = 0
    
    result['best_sample'] = samples[best_idx]
    result['best_sample_idx'] = best_idx
    
    return result


def compare_jobs(job1_metrics: Dict, job2_metrics: Dict, 
                 label1: str = "Job1", label2: str = "Job2") -> Dict:
    """Compare metrics between two jobs."""
    comparison = {
        'label1': label1,
        'label2': label2,
        'job1': job1_metrics,
        'job2': job2_metrics,
        'differences': {},
        'summary': {}
    }
    
    # Compare aggregate metrics
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        if metric in job1_metrics['aggregate'] and metric in job2_metrics['aggregate']:
            agg1 = job1_metrics['aggregate'][metric]
            agg2 = job2_metrics['aggregate'][metric]
            
            diff_mean = agg2['mean'] - agg1['mean']
            diff_best = agg2['best'] - agg1['best']
            
            comparison['differences'][metric] = {
                f'{label1}_mean': agg1['mean'],
                f'{label2}_mean': agg2['mean'],
                'diff_mean': diff_mean,
                f'{label1}_best': agg1['best'],
                f'{label2}_best': agg2['best'],
                'diff_best': diff_best,
                f'{label1}_std': agg1['std'],
                f'{label2}_std': agg2['std'],
            }
            
            # Determine which is better (higher is better for all these metrics)
            if abs(diff_mean) < 0.001:
                winner = "tie"
            elif diff_mean > 0:
                winner = label2
            else:
                winner = label1
            
            comparison['differences'][metric]['better'] = winner
    
    # Generate summary
    summary_lines = []
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        if metric in comparison['differences']:
            d = comparison['differences'][metric]
            diff = d['diff_mean']
            sign = "+" if diff > 0 else ""
            
            # Determine significance indicator
            if metric == 'plddt':
                if abs(diff) > 5:
                    sig = "***"
                elif abs(diff) > 3:
                    sig = "**"
                elif abs(diff) > 2:
                    sig = "*"
                else:
                    sig = ""
            else:  # iptm, ptm, ranking_score
                if abs(diff) > 0.05:
                    sig = "***"
                elif abs(diff) > 0.03:
                    sig = "**"
                elif abs(diff) > 0.02:
                    sig = "*"
                else:
                    sig = ""
            
            summary_lines.append(f"{metric}: {d[f'{label1}_mean']:.4f} vs {d[f'{label2}_mean']:.4f} ({sign}{diff:.4f}) {sig}")
    
    comparison['summary']['text'] = summary_lines
    
    return comparison


def print_comparison(comparison: Dict):
    """Print a formatted comparison summary."""
    label1 = comparison['label1']
    label2 = comparison['label2']
    
    print("=" * 60)
    print(f"Comparison: {label1} vs {label2}")
    print("=" * 60)
    print()
    
    print(f"Samples: {comparison['job1']['num_samples']} vs {comparison['job2']['num_samples']}")
    print()
    
    print("Metric Comparison (mean values):")
    print("-" * 60)
    print(f"{'Metric':<15} {label1:>12} {label2:>12} {'Diff':>10} {'Better':>10}")
    print("-" * 60)
    
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        if metric in comparison['differences']:
            d = comparison['differences'][metric]
            diff = d['diff_mean']
            sign = "+" if diff > 0 else ""
            
            print(f"{metric:<15} {d[f'{label1}_mean']:>12.4f} {d[f'{label2}_mean']:>12.4f} "
                  f"{sign}{diff:>9.4f} {d['better']:>10}")
    
    print("-" * 60)
    print()
    
    print("Best Sample Comparison:")
    print("-" * 60)
    print(f"{'Metric':<15} {label1:>12} {label2:>12} {'Diff':>10}")
    print("-" * 60)
    
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        if metric in comparison['differences']:
            d = comparison['differences'][metric]
            diff = d['diff_best']
            sign = "+" if diff > 0 else ""
            
            print(f"{metric:<15} {d[f'{label1}_best']:>12.4f} {d[f'{label2}_best']:>12.4f} "
                  f"{sign}{diff:>9.4f}")
    
    print("-" * 60)
    print()
    print("Significance indicators: * borderline, ** moderate, *** large difference")
    print()


def comparison_to_csv_row(job_name: str, comparison: Dict) -> Dict:
    """Convert a comparison to a flat dictionary for CSV output."""
    label1 = comparison['label1']
    label2 = comparison['label2']
    
    row = {
        'job_name': job_name,
        'num_samples_1': comparison['job1']['num_samples'],
        'num_samples_2': comparison['job2']['num_samples'],
    }
    
    # Add metrics for each condition and differences
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        if metric in comparison['differences']:
            d = comparison['differences'][metric]
            row[f'{metric}_1_mean'] = d.get(f'{label1}_mean')
            row[f'{metric}_2_mean'] = d.get(f'{label2}_mean')
            row[f'{metric}_diff_mean'] = d.get('diff_mean')
            row[f'{metric}_1_best'] = d.get(f'{label1}_best')
            row[f'{metric}_2_best'] = d.get(f'{label2}_best')
            row[f'{metric}_diff_best'] = d.get('diff_best')
            row[f'{metric}_better'] = d.get('better')
        else:
            row[f'{metric}_1_mean'] = None
            row[f'{metric}_2_mean'] = None
            row[f'{metric}_diff_mean'] = None
            row[f'{metric}_1_best'] = None
            row[f'{metric}_2_best'] = None
            row[f'{metric}_diff_best'] = None
            row[f'{metric}_better'] = None
    
    return row


def get_csv_fieldnames() -> List[str]:
    """Get the CSV column headers in order."""
    fieldnames = ['job_name', 'num_samples_1', 'num_samples_2']
    
    for metric in ['iptm', 'ptm', 'plddt', 'ranking_score']:
        fieldnames.extend([
            f'{metric}_1_mean',
            f'{metric}_2_mean', 
            f'{metric}_diff_mean',
            f'{metric}_1_best',
            f'{metric}_2_best',
            f'{metric}_diff_best',
            f'{metric}_better',
        ])
    
    return fieldnames


def main():
    parser = argparse.ArgumentParser(
        description="Compare AlphaFold3 prediction metrics between two runs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Compare two job directories
  python compare_job_metrics.py /path/to/job_bigdb /path/to/job_smalldb

  # With custom labels
  python compare_job_metrics.py /path/to/job1 /path/to/job2 --label1 "Big DB" --label2 "Small DB"

  # Save to JSON file
  python compare_job_metrics.py /path/to/job1 /path/to/job2 -o comparison.json
"""
    )
    
    parser.add_argument("job_dir_1", help="Path to first job output directory")
    parser.add_argument("job_dir_2", help="Path to second job output directory")
    parser.add_argument("--label1", default="Job1", help="Label for first job (default: Job1)")
    parser.add_argument("--label2", default="Job2", help="Label for second job (default: Job2)")
    parser.add_argument("-o", "--output", help="Output file path (optional)")
    parser.add_argument("-f", "--format", choices=['json', 'csv'], default='csv',
                        help="Output format: json or csv (default: csv)")
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress printed output")
    
    args = parser.parse_args()
    
    # Validate directories
    if not os.path.isdir(args.job_dir_1):
        print(f"Error: Directory not found: {args.job_dir_1}", file=sys.stderr)
        return 1
    
    if not os.path.isdir(args.job_dir_2):
        print(f"Error: Directory not found: {args.job_dir_2}", file=sys.stderr)
        return 1
    
    try:
        # Get metrics for both jobs
        job1_metrics = get_job_metrics(args.job_dir_1)
        job2_metrics = get_job_metrics(args.job_dir_2)
        
        # Compare
        comparison = compare_jobs(job1_metrics, job2_metrics, args.label1, args.label2)
        
        # Print summary
        if not args.quiet:
            print_comparison(comparison)
        
        # Save to file if requested
        if args.output:
            job_name = Path(args.job_dir_1).name
            
            if args.format == 'csv':
                row = comparison_to_csv_row(job_name, comparison)
                fieldnames = get_csv_fieldnames()
                
                with open(args.output, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerow(row)
            else:  # json
                with open(args.output, 'w') as f:
                    json.dump(comparison, f, indent=2)
            
            if not args.quiet:
                print(f"Results saved to: {args.output}")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
