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


def extract_chain_id(header):
    """
    Extract the chain ID from a FASTA header.
    
    For headers like '8c7m_1:A' or '8c7m_1:A\t275', extracts just 'A'.
    AlphaFold3 requires chain IDs to be uppercase letters only.
    
    Args:
        header: The FASTA header string (without '>')
    
    Returns:
        The extracted chain ID (single uppercase letter)
    """
    # First, split on whitespace/tab to remove any trailing info
    id_part = header.split()[0] if header.split() else header
    
    # If the ID contains ':', take the part after the last ':'
    if ':' in id_part:
        chain_id = id_part.split(':')[-1]
    else:
        # If no ':', use the last character if it's a single letter
        chain_id = id_part[-1] if id_part and id_part[-1].isalpha() else id_part
    
    chain_id = chain_id.upper()
    
    # AF3 requires IDs to be single uppercase letters; fall back to 'A'
    if len(chain_id) != 1 or not chain_id.isalpha():
        chain_id = 'A'
    
    return chain_id


def parse_fasta(fasta_path, exclude_ids=None, include_only=None):
    """
    Parse a FASTA file and return a list of (name, sequence) tuples.
    
    Args:
        fasta_path: Path to the FASTA file
        exclude_ids: Optional list of chain IDs to exclude. The function will
                     check if any excluded ID appears in the sequence name.
                     For example, if exclude_ids=['H', 'L'], it will skip
                     sequences with names like '7ox1_0:H' or '7ox1_0:L'.
        include_only: Optional list of chain IDs to include. If specified, only
                      sequences matching these IDs will be included. Takes precedence
                      over exclude_ids. For example, if include_only=['H', 'L'], it will
                      only include sequences like '7ox1_0:H' and '7ox1_0:L'.
    
    Returns:
        List of (name, sequence) tuples for filtered sequences
    """
    sequences = []
    current_name = None
    current_seq = []
    exclude_ids = exclude_ids or []
    include_only = include_only or []
    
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
                # Remove '>' and extract the chain ID
                header = line[1:].strip()
                current_name = extract_chain_id(header)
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
    
    # Filter sequences based on include_only or exclude_ids
    if include_only:
        # If include_only is specified, only keep matching sequences
        original_count = len(sequences)
        # Convert include_only to uppercase for comparison
        include_only_upper = [inc_id.upper() for inc_id in include_only]
        sequences = [
            (name, seq) for name, seq in sequences
            if name in include_only_upper
        ]
        included_count = len(sequences)
        if included_count > 0:
            print(f"[INFO] Included {included_count} sequence(s) based on include_only: {include_only}")
        
        if not sequences:
            raise ValueError(
                f"No sequences remaining after include_only filter. "
                f"None of the sequences matched include_only: {include_only}"
            )
    elif exclude_ids:
        # If only exclude_ids is specified, remove matching sequences
        original_count = len(sequences)
        # Convert exclude_ids to uppercase for comparison
        exclude_ids_upper = [exc_id.upper() for exc_id in exclude_ids]
        sequences = [
            (name, seq) for name, seq in sequences
            if name not in exclude_ids_upper
        ]
        excluded_count = original_count - len(sequences)
        if excluded_count > 0:
            print(f"[INFO] Excluded {excluded_count} sequence(s) based on exclude_ids: {exclude_ids}")
        
        if not sequences:
            raise ValueError(
                f"No sequences remaining after exclusion. "
                f"All sequences matched exclude_ids: {exclude_ids}"
            )
    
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
    parser.add_argument(
        "--exclude_ids",
        type=str,
        nargs="+",
        default=None,
        help=(
            "List of chain IDs to exclude from the job. "
            "Sequences with names containing ':<id>' will be skipped. "
            "Example: --exclude_ids H L will exclude sequences like '7ox1_0:H' and '7ox1_0:L'. "
            "Cannot be used together with --include-only."
        ),
    )
    parser.add_argument(
        "--include-only",
        type=str,
        nargs="+",
        default=None,
        help=(
            "List of chain IDs to include in the job. "
            "Only sequences matching these IDs will be included. "
            "Example: --include-only H L will only include sequences like '7ox1_0:H' and '7ox1_0:L'. "
            "Takes precedence over --exclude_ids."
        ),
    )

    args = parser.parse_args()

    try:
        # Validate input file
        if not os.path.isfile(args.fasta_file):
            raise FileNotFoundError(f"FASTA file not found: {args.fasta_file}")

        # Parse FASTA file
        print(f"[INFO] Parsing FASTA file: {args.fasta_file}")
        
        # Get include_only from args (handle both underscore and hyphen versions)
        include_only = getattr(args, 'include_only', None)
        
        if include_only:
            print(f"[INFO] Including only chain IDs: {include_only}")
        elif args.exclude_ids:
            print(f"[INFO] Excluding chain IDs: {args.exclude_ids}")
        
        sequences = parse_fasta(
            args.fasta_file, 
            exclude_ids=args.exclude_ids,
            include_only=include_only
        )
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
