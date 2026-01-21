#!/usr/bin/env python3

import json
import argparse
import os
import datetime
from pathlib import Path

PROTEIN_STR = "protein"

"""
Job Generator for Multi-Sequence FASTA Files

Creates a single AlphaFold3 job containing all sequences from a FASTA file.
Each sequence becomes a separate chain using its original name from the FASTA file.

Input: FASTA file with one or more sequences
Output: Single JSON job file with all sequences

FASTA Format:
>SequenceName1
SEQUENCE1
>SequenceName2
SEQUENCE2
...

Note: Chain IDs will be the sequence names from the FASTA file (e.g., SequenceName1, SequenceName2)
"""


def parse_fasta(fasta_path):
    """Parse a FASTA file and return a list of (name, sequence) tuples."""
    sequences = []
    current_name = None
    current_seq = []
    
    with open(fasta_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
                
            if line.startswith('>'):
                # Save previous sequence if exists
                if current_name is not None:
                    seq = ''.join(current_seq)
                    if seq:
                        sequences.append((current_name, seq))
                
                # Start new sequence
                current_name = line[1:].strip()  # Remove '>' and strip whitespace
                current_seq = []
            else:
                # Add to current sequence
                current_seq.append(line)
        
        # Don't forget the last sequence
        if current_name is not None:
            seq = ''.join(current_seq)
            if seq:
                sequences.append((current_name, seq))
    
    if not sequences:
        raise ValueError(f"No sequences found in FASTA file: {fasta_path}")
    
    return sequences


def create_json_job(job_name, model_seeds, sequences):
    """Creates a single JSON job structure."""
    return {
        "name": job_name,
        "modelSeeds": model_seeds,
        "sequences": sequences,
        "dialect": "alphafold3",
        "version": 1,
    }


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Create an AlphaFold3 JSON job from a FASTA file.\n"
            "All sequences in the FASTA file will be included in a single job.\n"
            "Chain IDs will use the original sequence names from the FASTA file."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "fasta_file",
        help="Path to input FASTA file containing one or more sequences."
    )
    parser.add_argument(
        "output_dir",
        help="Directory where output JSON job file will be created."
    )
    parser.add_argument(
        "--job_name",
        help="Custom job name (default: derived from FASTA filename)."
    )
    parser.add_argument(
        "--model_seeds",
        type=int,
        nargs="+",
        default=[1],
        help="List of model seeds to use (default: [1]).",
    )

    args = parser.parse_args()

    try:
        # Validate input file
        if not os.path.isfile(args.fasta_file):
            raise FileNotFoundError(f"FASTA file not found: {args.fasta_file}")

        # Parse FASTA file
        print(f"[INFO] Parsing FASTA file: {args.fasta_file}")
        sequences = parse_fasta(args.fasta_file)
        print(f"[INFO] Found {len(sequences)} sequence(s)")

        # Create output directory
        os.makedirs(args.output_dir, exist_ok=True)

        # Generate job name
        if args.job_name:
            job_name = args.job_name
        else:
            fasta_basename = Path(args.fasta_file).stem
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            job_name = f"job_{fasta_basename}_{timestamp}"

        # Build sequences list for AlphaFold3 job
        sequences_in_job = []
        for idx, (seq_name, seq) in enumerate(sequences):
            sequences_in_job.append({
                PROTEIN_STR: {
                    "id": seq_name,
                    "sequence": seq,
                }
            })
            print(f"  - Chain: {seq_name} ({len(seq)} residues)")

        # Create job data
        job_data = create_json_job(job_name, args.model_seeds, sequences_in_job)

        # Create job directory and write JSON file
        job_dir = os.path.join(args.output_dir, job_name)
        os.makedirs(job_dir, exist_ok=True)
        
        output_file_path = os.path.join(job_dir, f"{job_name}.json")
        with open(output_file_path, mode="w", encoding="utf-8") as json_file:
            json.dump(job_data, json_file, indent=4)

        print(f"\n[SUCCESS] Created job: {output_file_path}")
        print(f"  - Job name: {job_name}")
        print(f"  - Model seeds: {args.model_seeds}")
        print(f"  - Number of chains: {len(sequences_in_job)}")
        print(f"  - Chain IDs: {', '.join([seq_name for seq_name, _ in sequences])}")

    except FileNotFoundError as e:
        print(f"Error: {e}")
        return 1
    except ValueError as e:
        print(f"Error: {e}")
        return 1
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
