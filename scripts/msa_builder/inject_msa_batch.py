#!/usr/bin/env python3
"""
inject_msa_batch.py

Batch post-processor for AlphaFold3 job folders.

Takes a Tier-0 jobs folder (produced by process_fasta_folder.sh /
job_generator_from_fasta.py) and produces a parallel MSA-injected jobs folder
by running the full per-job CDR3 MSA pipeline:

    mmseqs_cdr_search.py search
        → matches_to_fasta.py
        → build_a3m.py
        → inject_msa_to_af3_json.py

Each job subfolder in --jobs-dir must contain exactly one <job_name>.json file.
The output folder mirrors the same subfolder structure.

Required extra input: --cdr3-map, a CSV with columns:
    job_name, chain_id, cdr3_aa

where job_name matches the subfolder name (and the job's "name" field in the JSON),
chain_id is the protein chain to build the MSA for, and cdr3_aa is the CDR3
amino-acid sequence used as the MMseqs2 query.
"""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_cdr3_map(cdr3_map_path: str) -> dict[str, tuple[str, str]]:
    """
    Load cdr3_map.csv.
    Returns {job_name: (chain_id, cdr3_aa)}.
    """
    result: dict[str, tuple[str, str]] = {}
    with open(cdr3_map_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"job_name", "chain_id", "cdr3_aa"}
        if not required.issubset(set(reader.fieldnames or [])):
            missing = required - set(reader.fieldnames or [])
            raise ValueError(
                f"cdr3_map.csv is missing required columns: {missing}. "
                f"Found columns: {reader.fieldnames}"
            )
        for row in reader:
            result[row["job_name"].strip()] = (
                row["chain_id"].strip(),
                row["cdr3_aa"].strip(),
            )
    return result


def find_job_json(job_dir: Path) -> Path | None:
    """Return the single JSON file in a job subfolder, or None."""
    jsons = list(job_dir.glob("*.json"))
    if len(jsons) == 1:
        return jsons[0]
    if len(jsons) > 1:
        # Prefer the one whose stem matches the folder name
        for j in jsons:
            if j.stem == job_dir.name:
                return j
        return jsons[0]
    return None


def get_chain_sequence(job_json: dict, chain_id: str) -> str | None:
    """Extract the amino-acid sequence for a given chain from the AF3 job JSON."""
    for entry in job_json.get("sequences", []):
        protein = entry.get("protein")
        if protein and protein.get("id", "").upper() == chain_id.upper():
            return protein.get("sequence", "")
    return None


def run_script(cmd: list[str], label: str) -> bool:
    """Run a subprocess command, stream stderr. Returns True on success."""
    result = subprocess.run(cmd, capture_output=False, text=True)
    if result.returncode != 0:
        print(f"  ERROR: {label} failed (exit {result.returncode}).", file=sys.stderr)
        return False
    return True


# ---------------------------------------------------------------------------
# Per-job pipeline
# ---------------------------------------------------------------------------

SCRIPTS_DIR = Path(__file__).parent


def process_job(
    job_name: str,
    job_json_path: Path,
    chain_id: str,
    cdr3_aa: str,
    db: str,
    mapping: str,
    output_job_dir: Path,
    workdir: Path,
    sensitivity: float,
    coverage: float,
    identity: float,
    max_hits: int | None,
    threads: int,
) -> bool:
    """
    Run the full CDR3 MSA pipeline for a single job.
    Returns True on success.
    """
    print(f"\n[{job_name}] chain={chain_id}  CDR3={cdr3_aa}", file=sys.stderr)

    # Load job JSON to get query sequence
    with open(job_json_path, encoding="utf-8") as f:
        job_data = json.load(f)

    query_seq = get_chain_sequence(job_data, chain_id)
    if not query_seq:
        print(
            f"  ERROR: chain '{chain_id}' not found in {job_json_path}. "
            "Check cdr3_map.csv chain_id matches the JSON.",
            file=sys.stderr,
        )
        return False

    job_workdir = workdir / job_name
    job_workdir.mkdir(parents=True, exist_ok=True)

    matches_csv = job_workdir / "matches.csv"
    hits_fasta = job_workdir / "hits.fasta"
    hits_a3m = job_workdir / "hits.a3m"

    # Step 1: CDR3 MMseqs2 search
    print(f"  [1/4] CDR3 search ...", file=sys.stderr)
    mmseqs_script = Path(__file__).parent.parent / "cdr_search" / "mmseqs_cdr_search.py"
    search_cmd = [
        sys.executable, str(mmseqs_script),
        "search",
        "--db", db,
        "--mapping", mapping,
        "--cdr3", cdr3_aa,
        "--output", str(matches_csv),
        "--sensitivity", str(sensitivity),
        "--coverage", str(coverage),
        "--identity", str(identity),
        "--temp-dir", str(job_workdir / "mmseqs_tmp"),
    ]
    if not run_script(search_cmd, "mmseqs_cdr_search.py search"):
        return False

    if not matches_csv.exists() or matches_csv.stat().st_size == 0:
        print(
            "  WARNING: No CDR3 matches found. A3M will contain only the query sequence.",
            file=sys.stderr,
        )
        # Write a trivial single-record FASTA for build_a3m.py
        with open(hits_fasta, "w", encoding="utf-8") as f:
            f.write(f">{chain_id}\n{query_seq}\n")
    else:
        # Step 2: matches.csv → hits.fasta
        print(f"  [2/4] Building hit FASTA ...", file=sys.stderr)
        m2f_cmd = [
            sys.executable, str(SCRIPTS_DIR / "matches_to_fasta.py"),
            "--matches", str(matches_csv),
            "--query-seq", query_seq,
            "--query-id", f"{job_name}_{chain_id}",
            "--output", str(hits_fasta),
        ]
        if max_hits is not None:
            m2f_cmd += ["--max-hits", str(max_hits)]
        if not run_script(m2f_cmd, "matches_to_fasta.py"):
            return False

    # Step 3: hits.fasta → hits.a3m
    print(f"  [3/4] Building A3M ...", file=sys.stderr)
    a3m_cmd = [
        sys.executable, str(SCRIPTS_DIR / "build_a3m.py"),
        "--input", str(hits_fasta),
        "--output", str(hits_a3m),
        "--threads", str(threads),
    ]
    if not run_script(a3m_cmd, "build_a3m.py"):
        return False

    # Step 4: inject A3M into JSON
    print(f"  [4/4] Injecting MSA into AF3 JSON ...", file=sys.stderr)
    output_job_dir.mkdir(parents=True, exist_ok=True)
    output_json = output_job_dir / job_json_path.name

    inject_cmd = [
        sys.executable, str(SCRIPTS_DIR / "inject_msa_to_af3_json.py"),
        "--json", str(job_json_path),
        "--a3m", str(hits_a3m),
        "--chain-id", chain_id,
        "--output", str(output_json),
    ]
    if not run_script(inject_cmd, "inject_msa_to_af3_json.py"):
        return False

    print(f"  => {output_json}", file=sys.stderr)
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Batch CDR3 MSA pipeline. Post-processes an existing AF3 jobs folder "
            "to produce a parallel MSA-injected jobs folder."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
cdr3_map.csv format:
    job_name,chain_id,cdr3_aa
    job_7ox1_20250301_120000,A,ARDYYYYGMDV
    job_8c7m_20250301_120001,A,CASGDYYYGMDV

Example:
  python3 inject_msa_batch.py \\
      --jobs-dir jobs_tier0/ \\
      --db mmseqs_cdr_db/cdr3_db_all \\
      --mapping mmseqs_cdr_db/seq_id_mapping.json \\
      --cdr3-map cdr3_map.csv \\
      --output-dir jobs_tier1/ \\
      --workdir msa_workdir/
""",
    )

    parser.add_argument("--jobs-dir", required=True,
                        help="Folder of Tier-0 job subdirectories (each containing one *.json).")
    parser.add_argument("--db", required=True,
                        help="MMseqs2 DB path prefix (e.g. mmseqs_cdr_db/cdr3_db_all).")
    parser.add_argument("--mapping", required=True,
                        help="seq_id_mapping.json produced by mmseqs_cdr_search.py create-db.")
    parser.add_argument("--cdr3-map", required=True,
                        help="CSV with columns: job_name, chain_id, cdr3_aa.")
    parser.add_argument("--output-dir", required=True,
                        help="Output directory for MSA-injected job folders.")
    parser.add_argument("--workdir", required=True,
                        help="Scratch directory for intermediate files per job.")

    # Search tuning
    parser.add_argument("--sensitivity", type=float, default=7.5,
                        help="MMseqs2 search sensitivity (default: 7.5).")
    parser.add_argument("--coverage", type=float, default=0.8,
                        help="MMseqs2 minimum query coverage (default: 0.8).")
    parser.add_argument("--identity", type=float, default=0.0,
                        help="MMseqs2 minimum sequence identity (default: 0.0).")
    parser.add_argument("--max-hits", type=int, default=None,
                        help="Maximum number of MSA hit sequences per job (default: no limit).")
    parser.add_argument("--threads", type=int, default=4,
                        help="Threads for mafft (default: 4).")

    # Job selection
    parser.add_argument("--only-jobs", nargs="+", default=None, metavar="JOB_NAME",
                        help="Process only these specific job names (space-separated).")
    parser.add_argument("--skip-existing", action="store_true",
                        help="Skip jobs whose output JSON already exists in --output-dir.")

    args = parser.parse_args()

    jobs_dir = Path(args.jobs_dir)
    output_dir = Path(args.output_dir)
    workdir = Path(args.workdir)

    if not jobs_dir.is_dir():
        print(f"ERROR: --jobs-dir not found: {jobs_dir}", file=sys.stderr)
        return 1
    if not Path(args.mapping).exists():
        print(f"ERROR: --mapping file not found: {args.mapping}", file=sys.stderr)
        return 1
    if not Path(args.cdr3_map).exists():
        print(f"ERROR: --cdr3-map file not found: {args.cdr3_map}", file=sys.stderr)
        return 1

    # Load CDR3 map
    try:
        cdr3_map = load_cdr3_map(args.cdr3_map)
    except (ValueError, KeyError) as e:
        print(f"ERROR loading cdr3_map: {e}", file=sys.stderr)
        return 1

    print(f"Loaded CDR3 map: {len(cdr3_map)} entries", file=sys.stderr)

    # Discover job subdirectories
    job_dirs = sorted([d for d in jobs_dir.iterdir() if d.is_dir()])
    if args.only_jobs:
        only_set = set(args.only_jobs)
        job_dirs = [d for d in job_dirs if d.name in only_set]

    if not job_dirs:
        print("No job directories found.", file=sys.stderr)
        return 0

    print(f"Found {len(job_dirs)} job(s) to process.", file=sys.stderr)

    succeeded = 0
    skipped = 0
    failed = 0
    not_in_map = 0

    for job_dir in job_dirs:
        job_name = job_dir.name

        if job_name not in cdr3_map:
            print(
                f"\nWARNING: '{job_name}' not found in cdr3_map.csv — skipping.",
                file=sys.stderr,
            )
            not_in_map += 1
            continue

        chain_id, cdr3_aa = cdr3_map[job_name]

        output_job_dir = output_dir / job_name
        output_json_candidate = output_job_dir / f"{job_name}.json"

        if args.skip_existing and output_json_candidate.exists():
            print(f"\n[{job_name}] already exists — skipping.", file=sys.stderr)
            skipped += 1
            continue

        job_json_path = find_job_json(job_dir)
        if job_json_path is None:
            print(
                f"\nWARNING: No JSON file found in {job_dir} — skipping.",
                file=sys.stderr,
            )
            failed += 1
            continue

        ok = process_job(
            job_name=job_name,
            job_json_path=job_json_path,
            chain_id=chain_id,
            cdr3_aa=cdr3_aa,
            db=args.db,
            mapping=args.mapping,
            output_job_dir=output_job_dir,
            workdir=workdir,
            sensitivity=args.sensitivity,
            coverage=args.coverage,
            identity=args.identity,
            max_hits=args.max_hits,
            threads=args.threads,
        )
        if ok:
            succeeded += 1
        else:
            failed += 1

    print("\n==========================================", file=sys.stderr)
    print(f"Batch complete", file=sys.stderr)
    print(f"  Succeeded : {succeeded}", file=sys.stderr)
    print(f"  Skipped   : {skipped}", file=sys.stderr)
    print(f"  Not in map: {not_in_map}", file=sys.stderr)
    print(f"  Failed    : {failed}", file=sys.stderr)
    print("==========================================", file=sys.stderr)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
