#!/usr/bin/env python3
"""Download nanobody chain FASTA sequences from RCSB PDB."""

import os
import sys
import time
import urllib.request
import urllib.error

OUTPUT_DIR = "data/benchAbsGray_subset/fastas"

# (entry_name, pdb_id, chain)
ENTRIES = [
    ("7nxx",   "7nxx", "B"),
    ("7q6c",   "7q6c", "K"),
    ("7r20",   "7r20", "B"),
    ("7sp8",   "7sp8", "B"),
    ("7sqp_0", "7sqp", "B"),
    ("7t83",   "7t83", "A"),
    ("7unz_0", "7unz", "C"),
    ("7vke",   "7vke", "B"),
    ("7wn0",   "7wn0", "B"),
    ("7x2j",   "7x2j", "B"),
    ("7x2l",   "7x2l", "B"),
    ("7x2m",   "7x2m", "B"),
    ("7x7e",   "7x7e", "A"),
    ("7xl0",   "7xl0", "A"),
    ("7z1x",   "7z1x", "C"),
    ("7zk1_0", "7zk1", "B"),
    ("7zk1_1", "7zk1", "C"),
    ("7zkz",   "7zkz", "C"),
    ("7zw1",   "7zw1", "C"),
    ("8b17",   "8b17", "B"),
    ("8b8i",   "8b8i", "A"),
    ("8be2",   "8be2", "N"),
    ("8c3l_0", "8c3l", "B"),
    ("8ce4",   "8ce4", "F"),
    ("8coh",   "8coh", "A"),
    ("8dqu",   "8dqu", "A"),
    ("8gni",   "8gni", "C"),
    ("8gz6",   "8gz6", "A"),
    ("8h3y",   "8h3y", "F"),
    ("8ont",   "8ont", "B"),
    ("8opr_0", "8opr", "B"),
    ("8opr_1", "8opr", "C"),
    ("8oud",   "8oud", "D"),
    ("8pyr",   "8pyr", "D"),
    ("8qf5",   "8qf5", "A"),
    ("8en3",   "8en3", "C"),
]


def extract_chain_from_fasta(fasta_text, pdb_id, chain):
    """Extract the sequence for a specific chain from RCSB multi-chain FASTA.

    RCSB headers look like:
      >7NXX_1|Chains A, B|...
      >7NXX_2|Chain C|...
    """
    header = None
    seq_lines = []
    found_header = None
    found_seq = []

    for line in fasta_text.splitlines():
        if line.startswith(">"):
            # Save previous record if it matched
            if found_header is not None:
                return found_header, "".join(found_seq)
            header = line
            seq_lines = []
            # Check if this header contains our chain
            # Parse "Chains A, B" or "Chain C" or "Chain C[auth K]" section
            parts = header.split("|")
            if len(parts) >= 2:
                chain_part = parts[1].strip()
                # "Chains A, B, C" or "Chain A" or "Chain C[auth K]"
                chain_part = chain_part.replace("Chains", "").replace("Chain", "").strip()
                chain_ids = set()
                for token in chain_part.split(","):
                    token = token.strip()
                    # Extract label chain id
                    label = token.split("[")[0].strip()
                    if label:
                        chain_ids.add(label)
                    # Extract auth chain id if present: [auth X]
                    if "[auth " in token:
                        auth = token.split("[auth ")[-1].rstrip("]").strip()
                        if auth:
                            chain_ids.add(auth)
                if chain in chain_ids:
                    found_header = header
                    found_seq = []
        else:
            if found_header is not None:
                found_seq.append(line.strip())
            seq_lines.append(line.strip())

    if found_header is not None:
        return found_header, "".join(found_seq)

    return None, None


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    success = 0
    failed = []
    # Cache downloaded PDB fastas to avoid re-downloading for entries sharing the same PDB
    fasta_cache = {}

    for entry_name, pdb_id, chain in ENTRIES:
        pdb_upper = pdb_id.upper()
        url = f"https://www.rcsb.org/fasta/entry/{pdb_upper}/display"

        print(f"[{entry_name}] Fetching {pdb_upper} chain {chain} ... ", end="", flush=True)

        try:
            if pdb_id in fasta_cache:
                fasta_text = fasta_cache[pdb_id]
            else:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    fasta_text = resp.read().decode("utf-8")
                fasta_cache[pdb_id] = fasta_text
                time.sleep(0.3)  # be polite to RCSB

            header, seq = extract_chain_from_fasta(fasta_text, pdb_id, chain)
            if seq is None:
                print(f"CHAIN {chain} NOT FOUND in FASTA")
                failed.append((entry_name, pdb_id, chain, "chain not found"))
                continue

            out_path = os.path.join(OUTPUT_DIR, f"{entry_name}.fasta")
            with open(out_path, "w") as f:
                f.write(f">{entry_name}_{chain} {header[1:]}\n")
                # Wrap at 80 chars
                for i in range(0, len(seq), 80):
                    f.write(seq[i : i + 80] + "\n")

            print(f"OK ({len(seq)} aa)")
            success += 1

        except urllib.error.HTTPError as e:
            print(f"HTTP {e.code}")
            failed.append((entry_name, pdb_id, chain, f"HTTP {e.code}"))
        except Exception as e:
            print(f"ERROR: {e}")
            failed.append((entry_name, pdb_id, chain, str(e)))

    print(f"\nDone: {success}/{len(ENTRIES)} downloaded to {OUTPUT_DIR}/")
    if failed:
        print("Failed:")
        for name, pdb, ch, reason in failed:
            print(f"  {name} ({pdb} chain {ch}): {reason}")


if __name__ == "__main__":
    main()
