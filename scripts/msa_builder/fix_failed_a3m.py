#!/usr/bin/env python3
"""
Fix A3M files for the 3 failed custom MSA targets:
- 7zk1_0: first seq has extra 'A' (128 vs 127), some rows have wrong width
- 8opr_1: first seq has His-tag (HHHHHH), some rows have wrong width
- 7q6c_0: MSA from wrong chain entirely (chain K instead of chain 0)

For 7zk1_0 and 8opr_1: fix first sequence to match query, drop mismatched rows.
For 7q6c_0: if no valid MSA exists, remove unpairedMsa from the job JSON.
"""

import json
import os
import sys

PROJECT = "/cs/labs/dina/lotemtzur/MSAproject"
JOBS_DIR = os.path.join(PROJECT, "data/benchAbsGray/af3_jobs_subset36_custom_msa")
MSA_DIR = os.path.join(PROJECT, "results/msa_k5")


def count_non_lower(s):
    return sum(1 for c in s if not c.islower())


def get_query_seq(target):
    path = os.path.join(JOBS_DIR, target, f"{target}.json")
    with open(path) as f:
        job = json.load(f)
    if isinstance(job, list):
        job = job[0]
    for s in job["sequences"]:
        if "protein" in s:
            return s["protein"]["sequence"]
    raise ValueError(f"No protein sequence in {path}")


def fix_a3m(a3m_path, query_seq):
    """Fix A3M: set first seq to query, drop rows with wrong alignment width."""
    expected_len = len(query_seq)
    with open(a3m_path) as f:
        lines = f.read().strip().split("\n")

    fixed_lines = []
    i = 0
    dropped = 0
    while i < len(lines):
        if lines[i].startswith(">"):
            header = lines[i]
            i += 1
            seq = lines[i] if i < len(lines) else ""
            i += 1

            if len(fixed_lines) == 0:
                # First entry: use exact query sequence
                fixed_lines.append(header)
                fixed_lines.append(query_seq)
            else:
                nl = count_non_lower(seq)
                if nl == expected_len:
                    fixed_lines.append(header)
                    fixed_lines.append(seq)
                else:
                    dropped += 1
        else:
            i += 1

    n_seqs = sum(1 for l in fixed_lines if l.startswith(">"))
    print(f"  Fixed: {n_seqs} sequences kept, {dropped} dropped")
    return "\n".join(fixed_lines) + "\n"


def inject_msa_to_json(target, a3m_content):
    """Inject fixed A3M into the job JSON."""
    path = os.path.join(JOBS_DIR, target, f"{target}.json")
    with open(path) as f:
        job = json.load(f)
    if isinstance(job, list):
        job = job[0]
        wrap = True
    else:
        wrap = False

    for s in job["sequences"]:
        if "protein" in s:
            s["protein"]["unpairedMsa"] = a3m_content
            break

    with open(path, "w") as f:
        json.dump([job] if wrap else job, f, indent=2)
    print(f"  Injected into {path}")


def remove_msa_from_json(target):
    """Remove unpairedMsa from job JSON."""
    path = os.path.join(JOBS_DIR, target, f"{target}.json")
    with open(path) as f:
        job = json.load(f)
    if isinstance(job, list):
        job = job[0]
        wrap = True
    else:
        wrap = False

    for s in job["sequences"]:
        if "protein" in s and "unpairedMsa" in s["protein"]:
            del s["protein"]["unpairedMsa"]
            break

    with open(path, "w") as f:
        json.dump([job] if wrap else job, f, indent=2)
    print(f"  Removed unpairedMsa from {path}")


def main():
    # Fix 7zk1_0
    print("=== 7zk1_0 ===")
    query = get_query_seq("7zk1_0")
    print(f"  Query len: {len(query)}")
    a3m_path = os.path.join(MSA_DIR, "7zk1_0/hits.a3m")
    fixed = fix_a3m(a3m_path, query)
    # Save fixed A3M
    fixed_path = os.path.join(MSA_DIR, "7zk1_0/hits_fixed.a3m")
    with open(fixed_path, "w") as f:
        f.write(fixed)
    inject_msa_to_json("7zk1_0", fixed)

    # Fix 8opr_1
    print("\n=== 8opr_1 ===")
    query = get_query_seq("8opr_1")
    print(f"  Query len: {len(query)}")
    a3m_path = os.path.join(MSA_DIR, "8opr_1/hits.a3m")
    fixed = fix_a3m(a3m_path, query)
    fixed_path = os.path.join(MSA_DIR, "8opr_1/hits_fixed.a3m")
    with open(fixed_path, "w") as f:
        f.write(fixed)
    inject_msa_to_json("8opr_1", fixed)

    # Fix 7q6c_0: wrong chain entirely
    print("\n=== 7q6c_0 ===")
    query = get_query_seq("7q6c_0")
    print(f"  Query len: {len(query)}, seq[:30]: {query[:30]}")
    a3m_path = os.path.join(MSA_DIR, "7q6c/hits.a3m")
    with open(a3m_path) as f:
        first_seq = f.read().strip().split("\n")[1]
    print(f"  A3M first seq[:30]: {first_seq[:30]} (len={len(first_seq)})")
    if first_seq[:20] != query[:20]:
        print("  MISMATCH: A3M is from a different chain. No valid MSA for this target.")
        print("  Removing unpairedMsa from job JSON (will use AF3 default MSA).")
        remove_msa_from_json("7q6c_0")
    else:
        fixed = fix_a3m(a3m_path, query)
        inject_msa_to_json("7q6c_0", fixed)

    print("\nDone! Re-run inference for these 3 targets.")


if __name__ == "__main__":
    main()
