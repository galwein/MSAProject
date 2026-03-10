#!/usr/bin/env python3
"""
inject_msa_to_af3_json.py

Inject a prebuilt A3M file into an AlphaFold3 job JSON as the unpairedMsa
(and optionally pairedMsa) field for a specific protein chain.

The target JSON structure after injection:
    {
        "protein": {
            "id": "A",
            "sequence": "...",
            "unpairedMsa": "<raw A3M content>"
        }
    }

AlphaFold3 accepts the A3M string directly in the unpairedMsa field.
"""

import argparse
import json
import sys
from pathlib import Path


def find_chain(sequences: list[dict], chain_id: str) -> tuple[int, dict] | tuple[None, None]:
    """
    Find the protein entry matching chain_id in the sequences list.
    Returns (index, protein_dict) or (None, None) if not found.
    """
    for i, entry in enumerate(sequences):
        protein = entry.get("protein")
        if protein and protein.get("id", "").upper() == chain_id.upper():
            return i, protein
    return None, None


def find_first_protein(sequences: list[dict]) -> tuple[int, dict] | tuple[None, None]:
    """Return (index, protein_dict) for the first protein entry."""
    for i, entry in enumerate(sequences):
        if "protein" in entry:
            return i, entry["protein"]
    return None, None


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Inject a prebuilt A3M into an AlphaFold3 job JSON as unpairedMsa "
            "for a specified protein chain."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Inject into chain A, write new file
  python3 inject_msa_to_af3_json.py \\
      --json job.json --a3m hits.a3m --chain-id A --output job_with_msa.json

  # Inject into first protein chain, overwrite in place
  python3 inject_msa_to_af3_json.py \\
      --json job.json --a3m hits.a3m --in-place

  # Inject both unpairedMsa and pairedMsa
  python3 inject_msa_to_af3_json.py \\
      --json job.json --a3m hits.a3m --paired-msa paired.a3m --chain-id A --output job_msa.json
""",
    )

    parser.add_argument("--json", required=True, dest="json_path", help="Input AF3 job JSON file.")
    parser.add_argument("--a3m", required=True, dest="a3m_path", help="A3M file to inject as unpairedMsa.")
    parser.add_argument(
        "--chain-id",
        default=None,
        help="Chain ID to inject MSA into (e.g. 'A'). "
             "Defaults to the first protein chain in the JSON.",
    )
    parser.add_argument(
        "--paired-msa",
        default=None,
        metavar="FILE",
        help="Optional A3M file to also inject as pairedMsa (for multimer runs).",
    )

    output_group = parser.add_mutually_exclusive_group(required=True)
    output_group.add_argument("--output", help="Write updated JSON to this path.")
    output_group.add_argument(
        "--in-place",
        action="store_true",
        help="Overwrite the input JSON file in place.",
    )

    args = parser.parse_args()

    # Read inputs
    json_path = Path(args.json_path)
    if not json_path.exists():
        print(f"ERROR: JSON file not found: {args.json_path}", file=sys.stderr)
        return 1

    a3m_path = Path(args.a3m_path)
    if not a3m_path.exists():
        print(f"ERROR: A3M file not found: {args.a3m_path}", file=sys.stderr)
        return 1

    with open(json_path, encoding="utf-8") as f:
        job = json.load(f)

    with open(a3m_path, encoding="utf-8") as f:
        unpaired_msa = f.read()

    paired_msa: str | None = None
    if args.paired_msa:
        paired_msa_path = Path(args.paired_msa)
        if not paired_msa_path.exists():
            print(f"ERROR: paired MSA file not found: {args.paired_msa}", file=sys.stderr)
            return 1
        with open(paired_msa_path, encoding="utf-8") as f:
            paired_msa = f.read()

    # Locate the target chain
    sequences = job.get("sequences")
    if not isinstance(sequences, list):
        print("ERROR: JSON has no 'sequences' list.", file=sys.stderr)
        return 1

    if args.chain_id:
        idx, protein = find_chain(sequences, args.chain_id)
        if protein is None:
            chain_ids = [
                e["protein"]["id"]
                for e in sequences
                if "protein" in e and "id" in e["protein"]
            ]
            print(
                f"ERROR: Chain '{args.chain_id}' not found in JSON. "
                f"Available protein chains: {chain_ids}",
                file=sys.stderr,
            )
            return 1
    else:
        idx, protein = find_first_protein(sequences)
        if protein is None:
            print("ERROR: No protein entries found in JSON.", file=sys.stderr)
            return 1
        print(
            f"No --chain-id specified; using first protein chain: '{protein.get('id')}'",
            file=sys.stderr,
        )

    chain_id = protein.get("id")
    seq_len = len(protein.get("sequence", ""))

    # Inject
    protein["unpairedMsa"] = unpaired_msa
    if paired_msa is not None:
        protein["pairedMsa"] = paired_msa

    sequences[idx]["protein"] = protein
    job["sequences"] = sequences

    # Write output
    out_path = json_path if args.in_place else Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(job, f, indent=4)

    msa_lines = unpaired_msa.count("\n>") + (1 if unpaired_msa.startswith(">") else 0)
    print(
        f"Injected unpairedMsa ({msa_lines} sequences) into chain '{chain_id}' "
        f"(sequence length {seq_len}). Wrote: {out_path}",
        file=sys.stderr,
    )
    if paired_msa is not None:
        paired_lines = paired_msa.count("\n>") + (1 if paired_msa.startswith(">") else 0)
        print(f"  Also injected pairedMsa ({paired_lines} sequences).", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
