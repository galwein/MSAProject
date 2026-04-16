#!/usr/bin/env python3
"""Extract original hit counts from March 26 SLURM .err logs in results/msa/.

Parses lines like:
  [multi-search] 110 unique sequences written to: ...
  Wrote 111 sequences to: .../hits.fasta (1 query + 110 hits)

Usage:
    python3 scripts/analysis/extract_k6_hits_from_logs.py
"""
import re
from pathlib import Path
from collections import defaultdict

MSA_DIR = Path("results/msa")

# Pattern: "[multi-search] N unique sequences written to: results/msa/<id>/matches.csv"
pat_unique = re.compile(
    r"\[multi-search\]\s+(\d+)\s+unique sequences written to:\s+results/msa/([^/]+)/matches\.csv"
)
# Pattern: "Wrote N sequences to: results/msa/<id>/hits.fasta (1 query + M hits)"
pat_wrote = re.compile(
    r"Wrote\s+(\d+)\s+sequences to:\s+results/msa/([^/]+)/hits\.fasta"
)

# Group logs by pdb_id, keep the latest completed run
hits_by_id = {}  # pdb_id -> (job_id, n_unique)

for err_file in sorted(MSA_DIR.glob("*_*.err")):
    name = err_file.stem  # e.g. "7z1c_0_1765361"
    parts = name.rsplit("_", 1)
    if len(parts) != 2:
        continue
    pdb_id, job_id = parts

    text = err_file.read_text(errors="replace")

    # Check if this is a cancelled job
    if "CANCELLED" in text:
        continue

    m = pat_unique.search(text)
    if m:
        n_unique = int(m.group(1))
        # Keep the latest completed job for each pdb_id
        if pdb_id not in hits_by_id or int(job_id) > hits_by_id[pdb_id][0]:
            hits_by_id[pdb_id] = (int(job_id), n_unique)

# Print results sorted by pdb_id
print(f"{'pdb_id':<12} {'k6_hits':>8} {'job_id':>10}")
print("-" * 32)
for pdb_id in sorted(hits_by_id):
    job_id, n = hits_by_id[pdb_id]
    print(f"{pdb_id:<12} {n:>8} {job_id:>10}")

print("-" * 32)
print(f"{'TOTAL':<12} {sum(v[1] for v in hits_by_id.values()):>8}")
print(f"Targets with data: {len(hits_by_id)}")
