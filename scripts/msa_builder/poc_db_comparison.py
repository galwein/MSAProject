#!/usr/bin/env python3
"""
poc_db_comparison.py

Proof-of-concept: compare CDR3 search results between the existing CDR3-only DB
and a newly built full-sequence VH DB, both queried with the same CDR3 sequence.

Also runs mmseqs result2msa on the full-seq DB hits to assess whether it can
produce a usable full-length A3M for AlphaFold3 — without needing mafft.

Usage
-----
# Step 1 — build full-seq DB and compare:
python3 poc_db_comparison.py \\
    --cdr3-db        mmseqs_cdr_db/cdr3_db_all \\
    --cdr3-mapping   mmseqs_cdr_db/seq_id_mapping.json \\
    --csv-files      data/SRR3544217_1_Heavy_Bulk.csv \\
    --cdr3-query     "ATTPRGSWYPWSPYDYW" \\
    --workdir        poc_workdir/

# Step 2 — reuse already-built full-seq DB (skip rebuild):
python3 poc_db_comparison.py \\
    --cdr3-db        mmseqs_cdr_db/cdr3_db_all \\
    --cdr3-mapping   mmseqs_cdr_db/seq_id_mapping.json \\
    --full-seq-db    poc_workdir/fullseq_db \\
    --full-seq-mapping poc_workdir/fullseq_mapping.json \\
    --cdr3-query     "ATTPRGSWYPWSPYDYW" \\
    --workdir        poc_workdir/

Output
------
- poc_workdir/report.txt          human-readable comparison report
- poc_workdir/cdr3_hits.tsv       raw convertalis output for CDR3 DB
- poc_workdir/fullseq_hits.tsv    raw convertalis output for full-seq DB
- poc_workdir/result2msa.a3m      A3M from mmseqs result2msa (full-seq DB)
- poc_workdir/fullseq_db*         the newly built full-seq MMseqs2 DB
"""

import argparse
import csv as csv_module
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

csv_module.field_size_limit(sys.maxsize)

# Required for a valid full-length sequence; fwr4_aa is intentionally excluded
# from REQUIRED_REGION_COLS because it is frequently absent in OAS data.
REQUIRED_REGION_COLS = ["fwr1_aa", "cdr1_aa", "fwr2_aa", "cdr2_aa", "fwr3_aa", "cdr3_aa"]
OPTIONAL_REGION_COLS = ["fwr4_aa"]


# ---------------------------------------------------------------------------
# OAS/AIRR CSV reader (same logic as mmseqs_cdr_search.py)
# ---------------------------------------------------------------------------

def _is_metadata_line(line: str) -> bool:
    s = line.lstrip("\ufeff").strip()
    return s.startswith("{") or s.startswith('"{')


class CsvDictReader:
    def __init__(self, path: str):
        self.path = path
        self._f = None

    def __enter__(self):
        self._f = open(self.path, "r", encoding="utf-8")
        first = self._f.readline()
        if not _is_metadata_line(first):
            self._f.seek(0)
        self.reader = csv_module.DictReader(self._f)
        return self.reader

    def __exit__(self, *args):
        if self._f:
            self._f.close()


# ---------------------------------------------------------------------------
# Full-seq DB builder
# ---------------------------------------------------------------------------

def reconstruct_full_seq(row: dict) -> str:
    """
    Concatenate per-region AA columns into a full variable-region sequence.
    All REQUIRED_REGION_COLS must be non-empty; OPTIONAL_REGION_COLS (fwr4_aa)
    are appended when present but do not cause the row to be rejected.
    """
    parts = []
    for col in REQUIRED_REGION_COLS:
        val = row.get(col, "")
        if not val or str(val).lower() in ("nan", "none", ""):
            return ""
        parts.append(str(val))
    for col in OPTIONAL_REGION_COLS:
        val = row.get(col, "")
        if val and str(val).lower() not in ("nan", "none", ""):
            parts.append(str(val))
    return "".join(parts)


def build_fullseq_db(csv_files: list[str], workdir: Path) -> tuple[str, str]:
    """
    Build a full-sequence MMseqs2 DB and a seq_id → original_seq_id mapping.
    Returns (db_prefix, mapping_json_path).
    """
    fasta_path = workdir / "fullseq.fasta"
    mapping: dict[str, str] = {}  # internal_id → original sequence_id from CSV
    seq_counter = 0
    skipped = 0

    print("Building full-sequence DB ...", file=sys.stderr)

    with open(fasta_path, "w", encoding="utf-8") as out:
        for csv_file in csv_files:
            print(f"  Reading: {csv_file}", file=sys.stderr)
            try:
                with CsvDictReader(csv_file) as reader:
                    for row in reader:
                        seq = reconstruct_full_seq(row)
                        if not seq:
                            skipped += 1
                            continue
                        internal_id = f"seq_{seq_counter}"
                        original_id = str(row.get("sequence_id", internal_id))
                        mapping[internal_id] = original_id
                        out.write(f">{internal_id}\n{seq}\n")
                        seq_counter += 1
            except Exception as e:
                print(f"  WARNING: error reading {csv_file}: {e}", file=sys.stderr)

    print(
        f"  {seq_counter} full-length sequences written ({skipped} skipped due to missing region columns).",
        file=sys.stderr,
    )

    db_prefix = str(workdir / "fullseq_db")
    subprocess.run(["mmseqs", "createdb", str(fasta_path), db_prefix], check=True)

    mapping_path = str(workdir / "fullseq_mapping.json")
    with open(mapping_path, "w", encoding="utf-8") as f:
        json.dump(mapping, f)

    print(f"  Full-seq DB: {db_prefix}", file=sys.stderr)
    return db_prefix, mapping_path


# ---------------------------------------------------------------------------
# MMseqs2 search helpers
# ---------------------------------------------------------------------------

def write_query_fasta(cdr3_query: str, path: Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(f">query_cdr3\n{cdr3_query}\n")


def run_search(
    query_fasta: Path,
    db: str,
    result_db: str,
    hits_tsv: Path,
    tmp: Path,
    sensitivity: float,
    coverage: float,
    identity: float,
    cov_mode: int = 2,
) -> None:
    tmp.mkdir(parents=True, exist_ok=True)
    query_db = str(tmp / "query_db")
    subprocess.run(["mmseqs", "createdb", str(query_fasta), query_db], check=True, capture_output=True)

    search_cmd = [
        "mmseqs", "search",
        query_db, db, result_db, str(tmp),
        "-s", str(sensitivity),
        "--min-seq-id", str(identity),
        "--cov-mode", str(cov_mode),
        "-c", str(coverage),
    ]
    result = subprocess.run(search_cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  mmseqs search failed:\n{result.stderr}", file=sys.stderr)
        raise subprocess.CalledProcessError(result.returncode, search_cmd)

    subprocess.run(
        ["mmseqs", "convertalis", query_db, db, result_db, str(hits_tsv),
         "--format-output", "query,target,pident,qcov,tcov,evalue,bits"],
        check=True, capture_output=True,
    )


def parse_hits_tsv(tsv_path: Path) -> dict[str, dict]:
    """Returns {target_id: {pident, qcov, tcov, evalue, bits}}."""
    hits = {}
    if not tsv_path.exists() or tsv_path.stat().st_size == 0:
        return hits
    with open(tsv_path, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 7:
                continue
            target = parts[1]
            hits[target] = {
                "pident": float(parts[2]),
                "qcov":   float(parts[3]),
                "tcov":   float(parts[4]),
                "evalue": float(parts[5]),
                "bits":   float(parts[6]),
            }
    return hits


# ---------------------------------------------------------------------------
# result2msa
# ---------------------------------------------------------------------------

def run_result2msa(
    query_db: str,
    target_db: str,
    result_db: str,
    output_a3m: Path,
) -> bool:
    """Run mmseqs result2msa and write A3M to output_a3m."""
    cmd = [
        "mmseqs", "result2msa",
        query_db, target_db, result_db, str(output_a3m),
        "--msa-format-mode", "3",  # A3M with full target sequences
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  result2msa failed:\n{result.stderr}", file=sys.stderr)
        return False
    # result2msa writes a binary MMseqs2 DB; convert it
    # In newer MMseqs2 the output is a plain A3M when --msa-format-mode 3 is used
    return True


def convert_msa_db_to_a3m(msa_db: str, output_a3m: Path) -> bool:
    """Convert MMseqs2 MSA result DB to plain A3M file."""
    cmd = ["mmseqs", "convert2fasta", msa_db, str(output_a3m)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Comparison & report
# ---------------------------------------------------------------------------

def map_ids(hits: dict[str, dict], mapping: dict[str, str]) -> dict[str, dict]:
    """Replace internal MMseqs2 IDs with original sequence_ids via mapping."""
    return {mapping.get(k, k): v for k, v in hits.items()}


def score_stats(hits: dict[str, dict], field: str) -> dict:
    vals = [h[field] for h in hits.values()]
    if not vals:
        return {"n": 0, "min": None, "max": None, "mean": None}
    return {
        "n": len(vals),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
        "mean": round(sum(vals) / len(vals), 3),
    }


def a3m_summary(a3m_path: Path) -> str:
    """Return a brief description of the A3M content."""
    if not a3m_path.exists() or a3m_path.stat().st_size == 0:
        return "  (empty or not produced)"

    headers = []
    seq_lengths = []
    current_seq = []
    with open(a3m_path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            if line.startswith(">"):
                if current_seq:
                    seq_lengths.append(len("".join(current_seq).replace("-", "").replace(".", "")))
                    current_seq = []
                headers.append(line[1:])
            else:
                current_seq.append(line)
    if current_seq:
        seq_lengths.append(len("".join(current_seq).replace("-", "").replace(".", "")))

    if not headers:
        return "  (no sequences found)"

    lines = [
        f"  Sequences in A3M : {len(headers)}",
        f"  Query (row 0)    : {headers[0][:80]}",
    ]
    if len(seq_lengths) >= 1:
        lines.append(f"  Query seq length : {seq_lengths[0]} AA (gaps excluded)")
    if len(seq_lengths) > 1:
        hit_lens = seq_lengths[1:]
        lines.append(
            f"  Hit seq lengths  : min={min(hit_lens)}  max={max(hit_lens)}  "
            f"mean={sum(hit_lens)//len(hit_lens)} AA (gaps excluded)"
        )
        # Flag if hits look full-length (mean > 80 AA = likely full VH, not just CDR3)
        mean_len = sum(hit_lens) / len(hit_lens)
        if mean_len > 80:
            lines.append("  ✓ Hit sequences appear FULL-LENGTH (mean > 80 AA) — usable for AF3!")
        else:
            lines.append(
                f"  ✗ Hit sequences appear SHORT (mean {mean_len:.0f} AA) "
                "— likely CDR3-region only, NOT suitable for AF3 unpairedMsa."
            )
    if len(headers) > 1:
        lines.append(f"\n  First 3 hit headers:")
        for h in headers[1:4]:
            lines.append(f"    {h[:100]}")
    return "\n".join(lines)


def write_report(
    report_path: Path,
    cdr3_query: str,
    cdr3_hits: dict,
    fullseq_hits: dict,
    a3m_path: Path,
    sensitivity: float,
    coverage: float,
    identity: float,
    cov_mode: int = 2,
) -> None:
    cdr3_ids = set(cdr3_hits)
    fullseq_ids = set(fullseq_hits)
    both = cdr3_ids & fullseq_ids
    only_cdr3 = cdr3_ids - fullseq_ids
    only_fullseq = fullseq_ids - cdr3_ids

    lines = [
        "=" * 70,
        "POC: CDR3 DB vs Full-Seq DB comparison",
        "=" * 70,
        f"Query CDR3      : {cdr3_query}",
        f"Sensitivity     : {sensitivity}",
        f"Coverage mode   : {cov_mode}  (0=bidirectional, 1=target, 2=query)",
        f"Query coverage  : {coverage}",
        f"Min identity    : {identity}",
        "",
        "─" * 70,
        "HIT COUNTS",
        "─" * 70,
        f"  CDR3 DB hits       : {len(cdr3_ids)}",
        f"  Full-seq DB hits   : {len(fullseq_ids)}",
        f"  In both DBs        : {len(both)} ({100*len(both)/max(len(cdr3_ids),1):.1f}% of CDR3 hits)",
        f"  Only in CDR3 DB    : {len(only_cdr3)}",
        f"  Only in full-seq DB: {len(only_fullseq)}",
        "",
        "─" * 70,
        "SCORE DISTRIBUTIONS  (pident = % identity over aligned CDR3 region)",
        "─" * 70,
        "  CDR3 DB:",
    ]

    for field in ("pident", "qcov"):
        s = score_stats(cdr3_hits, field)
        lines.append(f"    {field:8s}: n={s['n']}  min={s['min']}  max={s['max']}  mean={s['mean']}")

    lines += ["  Full-seq DB:"]
    for field in ("pident", "qcov"):
        s = score_stats(fullseq_hits, field)
        lines.append(f"    {field:8s}: n={s['n']}  min={s['min']}  max={s['max']}  mean={s['mean']}")

    # Score agreement for shared hits
    if both:
        pid_diffs = [abs(cdr3_hits[i]["pident"] - fullseq_hits[i]["pident"]) for i in both]
        lines += [
            "",
            f"  Shared hits — pident difference (CDR3 DB vs full-seq DB):",
            f"    max diff: {max(pid_diffs):.4f}   mean diff: {sum(pid_diffs)/len(pid_diffs):.4f}",
        ]
        if max(pid_diffs) < 0.02:
            lines.append("  ✓ Identity scores are essentially IDENTICAL across both DBs.")
        else:
            lines.append("  ✗ Identity scores DIFFER — borderline hits may not agree.")

    lines += [
        "",
        "─" * 70,
        "result2msa A3M ANALYSIS (full-seq DB)",
        "─" * 70,
        a3m_summary(a3m_path),
        "",
        "=" * 70,
        "CONCLUSION",
        "=" * 70,
    ]

    if len(both) >= 0.9 * max(len(cdr3_ids), 1) and (not pid_diffs or max(pid_diffs) < 0.02):
        lines.append(
            "  Hit sets largely AGREE between DBs. Switching to full-seq DB is safe.\n"
            "  Check A3M analysis above to decide if result2msa replaces mafft."
        )
    else:
        lines.append(
            "  Hit sets DIFFER. Investigate before switching DB design.\n"
            "  Consider adjusting sensitivity / coverage thresholds."
        )

    report = "\n".join(lines)
    print(report, file=sys.stderr)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print(f"\nReport written to: {report_path}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "POC: compare CDR3 search results between a CDR3-only DB and a full-seq VH DB. "
            "Also evaluates mmseqs result2msa A3M quality."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument("--cdr3-db", required=True,
                        help="Existing CDR3 MMseqs2 DB prefix (e.g. mmseqs_cdr_db/cdr3_db_all).")
    parser.add_argument("--cdr3-mapping", required=True,
                        help="seq_id_mapping.json from the CDR3 create-db run.")
    parser.add_argument("--cdr3-query", required=True,
                        help="CDR3 amino-acid sequence to use as query.")
    parser.add_argument("--workdir", required=True,
                        help="Working / output directory.")

    # Full-seq DB — either provide or build
    fsdb_group = parser.add_mutually_exclusive_group(required=True)
    fsdb_group.add_argument("--csv-files", nargs="+", metavar="CSV",
                             help="CSV files to build the full-seq DB from (same files used for CDR3 DB).")
    fsdb_group.add_argument("--full-seq-db", metavar="DB_PREFIX",
                             help="Existing full-seq MMseqs2 DB prefix (skip rebuild).")

    parser.add_argument("--full-seq-mapping", metavar="FILE",
                        help="Mapping JSON for existing full-seq DB (required with --full-seq-db).")

    # Search params
    parser.add_argument("--sensitivity", type=float, default=7.5)
    parser.add_argument("--coverage",    type=float, default=0.8)
    parser.add_argument("--identity",    type=float, default=0.0)
    parser.add_argument(
        "--cov-mode", type=int, default=2,
        choices=[0, 1, 2],
        help=(
            "MMseqs2 coverage mode: "
            "0=bidirectional (max of query/target cov), "
            "1=target cov (fraction of TARGET covered — wrong for short query vs long DB), "
            "2=query cov (fraction of QUERY covered — correct for CDR3 query vs full-seq DB). "
            "Default: 2."
        ),
    )

    args = parser.parse_args()

    workdir = Path(args.workdir)
    workdir.mkdir(parents=True, exist_ok=True)

    # ── Resolve full-seq DB ──────────────────────────────────────────────────
    if args.full_seq_db:
        fullseq_db = args.full_seq_db
        if not args.full_seq_mapping:
            print("ERROR: --full-seq-mapping is required when using --full-seq-db.", file=sys.stderr)
            return 1
        fullseq_mapping_path = args.full_seq_mapping
    else:
        fullseq_db, fullseq_mapping_path = build_fullseq_db(args.csv_files, workdir)

    # ── Load mappings ────────────────────────────────────────────────────────
    with open(args.cdr3_mapping, encoding="utf-8") as f:
        cdr3_mapping_raw = json.load(f)
    # cdr3 mapping: {internal_id: {file, row_index, cdr1, cdr2, cdr3}}
    # We need internal_id → something stable; use the internal_id itself as key
    # (the CDR3 DB doesn't have original sequence_id in the mapping, only CSV row info)

    with open(fullseq_mapping_path, encoding="utf-8") as f:
        fullseq_mapping = json.load(f)  # {internal_id: original_sequence_id}

    # ── Write query FASTA ────────────────────────────────────────────────────
    query_fasta = workdir / "query.fasta"
    write_query_fasta(args.cdr3_query, query_fasta)

    # ── Search CDR3 DB ───────────────────────────────────────────────────────
    print("\n[1/3] Searching CDR3 DB ...", file=sys.stderr)
    cdr3_result_db = str(workdir / "cdr3_result_db")
    cdr3_hits_tsv = workdir / "cdr3_hits.tsv"
    run_search(
        query_fasta=query_fasta,
        db=args.cdr3_db,
        result_db=cdr3_result_db,
        hits_tsv=cdr3_hits_tsv,
        tmp=workdir / "cdr3_tmp",
        sensitivity=args.sensitivity,
        coverage=args.coverage,
        identity=args.identity,
        cov_mode=args.cov_mode,
    )
    cdr3_hits_raw = parse_hits_tsv(cdr3_hits_tsv)
    print(f"  CDR3 DB: {len(cdr3_hits_raw)} hits", file=sys.stderr)

    # ── Search full-seq DB ───────────────────────────────────────────────────
    print("\n[2/3] Searching full-seq DB ...", file=sys.stderr)
    fullseq_result_db = str(workdir / "fullseq_result_db")
    fullseq_hits_tsv = workdir / "fullseq_hits.tsv"
    run_search(
        query_fasta=query_fasta,
        db=fullseq_db,
        result_db=fullseq_result_db,
        hits_tsv=fullseq_hits_tsv,
        tmp=workdir / "fullseq_tmp",
        sensitivity=args.sensitivity,
        coverage=args.coverage,
        identity=args.identity,
        cov_mode=args.cov_mode,
    )
    fullseq_hits_raw = parse_hits_tsv(fullseq_hits_tsv)
    print(f"  Full-seq DB: {len(fullseq_hits_raw)} hits", file=sys.stderr)

    # Map full-seq internal IDs → original sequence_ids for fair comparison
    fullseq_hits = map_ids(fullseq_hits_raw, fullseq_mapping)

    # For CDR3 DB, internal IDs are seq_0, seq_1, ... — no stable sequence_id
    # in the mapping. Use internal IDs as-is for the hit-set comparison.
    cdr3_hits = cdr3_hits_raw

    # ── result2msa ───────────────────────────────────────────────────────────
    print("\n[3/3] Running result2msa on full-seq hits ...", file=sys.stderr)
    msa_db = str(workdir / "fullseq_msa_db")
    a3m_path = workdir / "result2msa.a3m"
    fullseq_query_db = str(workdir / "fullseq_tmp" / "query_db")

    msa_ok = run_result2msa(
        query_db=fullseq_query_db,
        target_db=fullseq_db,
        result_db=fullseq_result_db,
        output_a3m=Path(msa_db),
    )

    if msa_ok:
        # result2msa writes an MMseqs2 DB; convert to FASTA/A3M
        converted = convert_msa_db_to_a3m(msa_db, a3m_path)
        if not converted:
            # Some MMseqs2 versions write plain A3M directly with --msa-format-mode 3
            if Path(msa_db).exists() and Path(msa_db).stat().st_size > 0:
                import shutil
                shutil.copy(msa_db, a3m_path)
    else:
        print("  result2msa failed or produced no output.", file=sys.stderr)

    # ── Report ───────────────────────────────────────────────────────────────
    write_report(
        report_path=workdir / "report.txt",
        cdr3_query=args.cdr3_query,
        cdr3_hits=cdr3_hits,
        fullseq_hits=fullseq_hits,
        a3m_path=a3m_path,
        sensitivity=args.sensitivity,
        coverage=args.coverage,
        identity=args.identity,
        cov_mode=args.cov_mode,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
