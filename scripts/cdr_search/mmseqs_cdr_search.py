#!/usr/bin/env python3
"""
MMseqs2-based CDR sequence search for antibody data.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple

import pandas as pd

MMSEQS = os.environ.get("MMSEQS", "mmseqs")


def check_mmseqs2() -> bool:
    """Check if MMseqs2 is installed and available."""
    try:
        subprocess.run([MMSEQS, "version"], capture_output=True, text=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def _is_metadata_json_line(first_line: str) -> bool:
    """
    Detect AIRR-style metadata first line.

    Handles:
    - {"Run": ...}
    - "{""Run"": ...}"  (quoted JSON cell)
    """
    s = first_line.lstrip("\ufeff").strip()
    return s.startswith("{") or s.startswith("\"{")


class CsvDictReader:
    """Open CSV with metadata-header handling and large-field support."""

    def __init__(self, path: str):
        self.path = path
        self._f = None
        self.reader = None

    def __enter__(self):
        import csv as csv_module

        csv_module.field_size_limit(sys.maxsize)
        self._f = open(self.path, "r", encoding="utf-8")
        first_line = self._f.readline()
        if not _is_metadata_json_line(first_line):
            self._f.seek(0)
        self.reader = csv_module.DictReader(self._f)
        return self.reader

    def __exit__(self, exc_type, exc, tb):
        if self._f:
            self._f.close()
        return False


def _detect_cdr_columns(columns: List[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Detect CDR1/CDR2/CDR3 amino acid columns from header list."""
    cdr1_col = cdr2_col = cdr3_col = None
    for col in columns:
        col_lower = col.lower()
        if "cdr1" in col_lower and ("aa" in col_lower or "amino" in col_lower):
            cdr1_col = col
        elif "cdr2" in col_lower and ("aa" in col_lower or "amino" in col_lower):
            cdr2_col = col
        elif "cdr3" in col_lower and ("aa" in col_lower or "amino" in col_lower):
            cdr3_col = col
    return cdr1_col, cdr2_col, cdr3_col


def _detect_metadata_skiprows(csv_file: str) -> int:
    """Return number of rows to skip (1 if OAS metadata JSON header, else 0)."""
    with open(csv_file, "r", encoding="utf-8") as f:
        first_line = f.readline()
    return 1 if _is_metadata_json_line(first_line) else 0


def extract_cdr_sequences(csv_files: List[str], cdr_type: str = "all") -> Tuple[pd.DataFrame, Dict[str, Dict[str, object]]]:
    """Extract CDR sequences from CSV files."""
    all_rows = []
    seq_id_to_row: Dict[str, Dict[str, object]] = {}
    seq_counter = 0

    for csv_file in csv_files:
        print(f"Reading {csv_file}...", file=sys.stderr)
        try:
            skip = _detect_metadata_skiprows(csv_file)
            # Read only the header to detect CDR columns
            header_df = pd.read_csv(csv_file, skiprows=skip, nrows=0)
            cdr1_col, cdr2_col, cdr3_col = _detect_cdr_columns(header_df.columns.tolist())

            if not cdr3_col:
                print(f"Warning: Could not find CDR columns in {csv_file}", file=sys.stderr)
                print(f"  Available columns: {header_df.columns.tolist()[:10]}...", file=sys.stderr)
                continue

            # Read only the needed columns
            usecols = [c for c in (cdr1_col, cdr2_col, cdr3_col) if c is not None]
            chunk = pd.read_csv(csv_file, skiprows=skip, usecols=usecols, dtype=str, low_memory=False)

            # Filter: CDR3 must be non-empty and not NaN
            chunk = chunk[chunk[cdr3_col].notna() & (chunk[cdr3_col] != "") & (chunk[cdr3_col].str.lower() != "nan")]
            chunk = chunk.reset_index(drop=True)

            if chunk.empty:
                continue

            cdr1_vals = chunk[cdr1_col].fillna("") if cdr1_col else pd.Series("", index=chunk.index)
            cdr2_vals = chunk[cdr2_col].fillna("") if cdr2_col else pd.Series("", index=chunk.index)
            cdr3_vals = chunk[cdr3_col].fillna("")

            for row_idx in range(len(chunk)):
                cdr1_seq = cdr1_vals.iloc[row_idx]
                cdr2_seq = cdr2_vals.iloc[row_idx]
                cdr3_seq = cdr3_vals.iloc[row_idx]

                if cdr_type == "all":
                    combined_seq = f"{cdr1_seq}|{cdr2_seq}|{cdr3_seq}"
                elif cdr_type == "cdr1":
                    combined_seq = cdr1_seq
                elif cdr_type == "cdr2":
                    combined_seq = cdr2_seq
                else:
                    combined_seq = cdr3_seq

                seq_id = f"seq_{seq_counter}"
                seq_counter += 1
                seq_id_to_row[seq_id] = {
                    "file": csv_file,
                    "row_index": row_idx,
                    "cdr1": cdr1_seq,
                    "cdr2": cdr2_seq,
                    "cdr3": cdr3_seq,
                }
                all_rows.append(
                    {
                        "seq_id": seq_id,
                        "sequence": combined_seq,
                        "cdr1": cdr1_seq,
                        "cdr2": cdr2_seq,
                        "cdr3": cdr3_seq,
                        "source_file": csv_file,
                        "row_index": row_idx,
                    }
                )
        except Exception as e:
            print(f"Warning: Error reading {csv_file}: {e}", file=sys.stderr)
            continue

    return pd.DataFrame(all_rows), seq_id_to_row


def create_fasta_from_dataframe(df: pd.DataFrame, output_file: str) -> None:
    """Create a FASTA file from DataFrame with sequences."""
    with open(output_file, "w", encoding="utf-8") as f:
        for _, row in df.iterrows():
            seq_id = row["seq_id"]
            sequence = str(row["sequence"]).replace("|", "")
            f.write(f">{seq_id}\n{sequence}\n")


def create_mmseqs_db_streaming(
    csv_files: List[str], output_db: str, cdr_type: str = "cdr3", temp_dir: Optional[str] = None
) -> str:
    """Create an MMseqs2 database from CDR sequences, streaming to avoid OOM.

    Processes one CSV at a time: writes FASTA + mapping lines incrementally,
    keeping only one CSV's data in memory at any point.
    """
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="mmseqs_cdr_")
    else:
        os.makedirs(temp_dir, exist_ok=True)

    fasta_file = os.path.join(temp_dir, "sequences.fasta")
    mapping_file = os.path.join(temp_dir, "seq_id_mapping.jsonl")
    seq_counter = 0

    print(f"Streaming CDR extraction from {len(csv_files)} CSV files...", file=sys.stderr)
    with open(fasta_file, "w", encoding="utf-8") as fasta_f, \
         open(mapping_file, "w", encoding="utf-8") as map_f:
        for csv_idx, csv_file in enumerate(csv_files):
            if csv_idx % 100 == 0:
                print(f"  Processing CSV {csv_idx+1}/{len(csv_files)}...", file=sys.stderr)
            try:
                skip = _detect_metadata_skiprows(csv_file)
                header_df = pd.read_csv(csv_file, skiprows=skip, nrows=0)
                cdr1_col, cdr2_col, cdr3_col = _detect_cdr_columns(header_df.columns.tolist())

                if not cdr3_col:
                    continue

                usecols = [c for c in (cdr1_col, cdr2_col, cdr3_col) if c is not None]
                chunk = pd.read_csv(csv_file, skiprows=skip, usecols=usecols, dtype=str, low_memory=False)
                chunk = chunk[chunk[cdr3_col].notna() & (chunk[cdr3_col] != "") & (chunk[cdr3_col].str.lower() != "nan")]
                chunk = chunk.reset_index(drop=True)

                if chunk.empty:
                    continue

                cdr1_vals = chunk[cdr1_col].fillna("") if cdr1_col else pd.Series("", index=chunk.index)
                cdr2_vals = chunk[cdr2_col].fillna("") if cdr2_col else pd.Series("", index=chunk.index)
                cdr3_vals = chunk[cdr3_col].fillna("")

                for row_idx in range(len(chunk)):
                    cdr1_seq = cdr1_vals.iloc[row_idx]
                    cdr2_seq = cdr2_vals.iloc[row_idx]
                    cdr3_seq = cdr3_vals.iloc[row_idx]

                    if cdr_type == "all":
                        sequence = f"{cdr1_seq}{cdr2_seq}{cdr3_seq}"
                    elif cdr_type == "cdr1":
                        sequence = cdr1_seq
                    elif cdr_type == "cdr2":
                        sequence = cdr2_seq
                    else:
                        sequence = cdr3_seq

                    if not sequence:
                        continue

                    seq_id = f"seq_{seq_counter}"
                    seq_counter += 1

                    # Write FASTA entry
                    fasta_f.write(f">{seq_id}\n{sequence}\n")
                    # Write mapping entry (one JSON object per line)
                    map_f.write(json.dumps({
                        "id": seq_id,
                        "file": csv_file,
                        "row_index": row_idx,
                        "cdr1": cdr1_seq,
                        "cdr2": cdr2_seq,
                        "cdr3": cdr3_seq,
                    }) + "\n")
            except Exception as e:
                print(f"Warning: Error reading {csv_file}: {e}", file=sys.stderr)
                continue

    if seq_counter == 0:
        raise ValueError("No CDR sequences found in input files")

    print(f"Extracted {seq_counter} sequences. Creating MMseqs2 database...", file=sys.stderr)
    subprocess.run([MMSEQS, "createdb", fasta_file, output_db], capture_output=True, text=True, check=True)
    print(f"Database created successfully: {output_db}", file=sys.stderr)
    print(f"Mapping file (JSONL): {mapping_file}", file=sys.stderr)
    return mapping_file


def _read_line_by_number(filepath: str, line_num_0based: int) -> str:
    """Read a specific line from a large JSONL file using a byte-offset index.

    Requires a companion .idx file (built by build_jsonl_index.py) containing
    8-byte little-endian offsets for each line. Falls back to chunk-based
    scanning if no index exists.
    """
    import struct

    idx_path = os.path.realpath(filepath) + ".idx"
    if not os.path.exists(idx_path):
        # Try the non-resolved path as well (backwards compat)
        idx_path = filepath + ".idx"
    if os.path.exists(idx_path):
        # O(1) lookup via pre-built index
        with open(idx_path, "rb") as idx_f:
            idx_f.seek(line_num_0based * 8)
            raw = idx_f.read(8)
            if len(raw) < 8:
                return ""
            offset = struct.unpack("<Q", raw)[0]
        with open(filepath, "rb") as f:
            f.seek(offset)
            line = f.readline()
            return line.decode("utf-8").strip()

    # Fallback: chunk-based scan (slow for large files on NFS)
    print(f"  WARNING: no .idx index for {filepath} — scanning sequentially (slow)", file=sys.stderr)
    CHUNK = 64 * 1024 * 1024
    target = line_num_0based
    counted = 0
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                return ""
            newlines_in_chunk = chunk.count(b"\n")
            if counted + newlines_in_chunk > target:
                offset = 0
                remaining = target - counted
                for _ in range(remaining):
                    offset = chunk.index(b"\n", offset) + 1
                end = chunk.find(b"\n", offset)
                if end == -1:
                    line_start = chunk[offset:]
                    extra = f.read(CHUNK)
                    end2 = extra.find(b"\n")
                    if end2 == -1:
                        return (line_start + extra).decode("utf-8")
                    return (line_start + extra[:end2]).decode("utf-8")
                return chunk[offset:end].decode("utf-8")
            counted += newlines_in_chunk
    return ""


def load_mapping(mapping_file: str, target_ids: Optional[set] = None) -> Dict[str, Dict[str, object]]:
    """Load a mapping file in either JSON or JSONL format.

    Format is detected by file extension: .jsonl → line-delimited JSON,
    .json → single JSON object.

    If target_ids is provided, only entries with matching IDs are loaded.
    For JSONL with sequential IDs (seq_0, seq_1, ...), uses chunk-based
    binary reads to jump to specific lines efficiently on NFS.
    """
    is_jsonl = mapping_file.endswith(".jsonl")

    # Fast return for empty target set (no hits to look up)
    if target_ids is not None and len(target_ids) == 0:
        return {}

    if not is_jsonl:
        # Legacy single-JSON format — load entire file
        with open(mapping_file, "r", encoding="utf-8") as f:
            full = json.load(f)
        if target_ids is not None:
            return {k: v for k, v in full.items() if k in target_ids}
        return full

    # JSONL format with sequential IDs: extract specific lines by number
    if target_ids is not None and len(target_ids) > 0:
        # Parse line numbers from seq_N IDs
        line_numbers = {}  # 0-based line_num → target_id
        fallback_ids = set()
        for tid in target_ids:
            if tid.startswith("seq_"):
                try:
                    n = int(tid[4:])
                    line_numbers[n] = tid
                except ValueError:
                    fallback_ids.add(tid)
            else:
                fallback_ids.add(tid)

        mapping = {}

        if line_numbers:
            # Batch read: keep file handles open for all lookups (avoids NFS open/close overhead)
            import struct
            idx_path = os.path.realpath(mapping_file) + ".idx"
            if not os.path.exists(idx_path):
                idx_path = mapping_file + ".idx"

            if os.path.exists(idx_path):
                sorted_items = sorted(line_numbers.items())
                total = len(sorted_items)
                with open(idx_path, "rb") as idx_f, open(mapping_file, "rb") as data_f:
                    for i, (line_num, tid) in enumerate(sorted_items):
                        idx_f.seek(line_num * 8)
                        raw = idx_f.read(8)
                        if len(raw) < 8:
                            print(f"  WARNING: could not read index for line {line_num} ({tid})", file=sys.stderr)
                            continue
                        offset = struct.unpack("<Q", raw)[0]
                        data_f.seek(offset)
                        line = data_f.readline().decode("utf-8").strip()
                        if line:
                            entry = json.loads(line)
                            mapping[entry["id"]] = entry
                        else:
                            print(f"  WARNING: empty line at {line_num} for {tid}", file=sys.stderr)
                        if (i + 1) % 500 == 0:
                            print(f"  Mapped {i+1}/{total} entries...", file=sys.stderr)
                print(f"  Mapped {total}/{total} entries (done).", file=sys.stderr)
            else:
                # No index — fall back to per-entry lookup
                for line_num, tid in sorted(line_numbers.items()):
                    line_content = _read_line_by_number(mapping_file, line_num)
                    if line_content:
                        entry = json.loads(line_content)
                        mapping[entry["id"]] = entry
                    else:
                        print(f"  WARNING: could not read line {line_num} for {tid}", file=sys.stderr)

        # Handle any non-sequential IDs with streaming fallback
        if fallback_ids:
            with open(mapping_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    entry = json.loads(line)
                    if entry["id"] in fallback_ids:
                        mapping[entry["id"]] = entry
                        if len(mapping) == len(target_ids):
                            break
        return mapping

    # No target filter — stream everything (rare, avoid for large files)
    mapping = {}
    with open(mapping_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            mapping[entry["id"]] = entry
    return mapping


def create_mmseqs_db(csv_files: List[str], output_db: str, cdr_type: str = "cdr3", temp_dir: Optional[str] = None) -> str:
    """Create an MMseqs2 database from CDR sequences in CSV files.

    Uses streaming mode to avoid loading all CSVs into memory at once.
    """
    return create_mmseqs_db_streaming(csv_files, output_db, cdr_type=cdr_type, temp_dir=temp_dir)


def search_mmseqs_db(
    query_sequences: Dict[str, str],
    db_name: str,
    output_file: str,
    mapping_file: str,
    sensitivity: float = 7.5,
    coverage: float = 0.5,
    identity: float = 0.0,
    evalue: float = 100000.0,
    max_seqs: int = 10000,
    exhaustive_search: bool = False,
    kmer_length: int = 0,
    temp_dir: Optional[str] = None,
):
    """Search query CDR sequences against MMseqs2 database."""
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="mmseqs_search_")
    else:
        os.makedirs(temp_dir, exist_ok=True)

    # --- Run MMseqs2 search first (before loading mapping) ---
    query_fasta = os.path.join(temp_dir, "query.fasta")
    with open(query_fasta, "w", encoding="utf-8") as f:
        for query_id, sequence in query_sequences.items():
            f.write(f">{query_id}\n{sequence}\n")

    query_db = os.path.join(temp_dir, "query_db")
    createdb_result = subprocess.run([MMSEQS, "createdb", query_fasta, query_db], capture_output=True, text=True)
    if createdb_result.returncode != 0:
        print(f"mmseqs createdb FAILED (exit {createdb_result.returncode}):", file=sys.stderr)
        print(f"  stdout: {createdb_result.stdout.strip()}", file=sys.stderr)
        print(f"  stderr: {createdb_result.stderr.strip()}", file=sys.stderr)
        print(f"  query_fasta: {query_fasta}", file=sys.stderr)
        raise subprocess.CalledProcessError(createdb_result.returncode, createdb_result.args)

    result_db = os.path.join(temp_dir, "result_db")
    print(f"Searching database (sensitivity={sensitivity}, coverage={coverage}, evalue={evalue})...", file=sys.stderr)
    cmd = [
        MMSEQS,
        "search",
        query_db,
        db_name,
        result_db,
        temp_dir,
        "-s", str(sensitivity),
        "--min-seq-id", str(identity),
        "--cov-mode", "2",  # query coverage: aligned/query_len >= c (correct for short CDR queries)
        "-c", str(coverage),
        "-e", str(evalue),
        "--max-seqs", str(max_seqs),
    ]
    if exhaustive_search:
        cmd.extend(["--exhaustive-search", "1"])
    if kmer_length > 0:
        cmd.extend(["-k", str(kmer_length)])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print("ERROR: mmseqs search failed.", file=sys.stderr)
        if proc.stderr:
            print(proc.stderr, file=sys.stderr)
        raise subprocess.CalledProcessError(proc.returncode, cmd)

    result_tsv = os.path.join(temp_dir, "result.tsv")
    subprocess.run(
        [MMSEQS, "convertalis", query_db, db_name, result_db, result_tsv],
        capture_output=True,
        check=True,
    )

    # --- Parse result.tsv to collect hit target_ids ---
    hit_rows = []  # (query_id, target_id, identity, coverage)
    needed_ids = set()
    with open(result_tsv, "r", encoding="utf-8") as f:
        for line in f:
            fields = line.strip().split("\t")
            if len(fields) < 3:
                continue
            target_id = fields[1]
            needed_ids.add(target_id)
            hit_rows.append((fields[0], target_id, float(fields[2]),
                             float(fields[3]) if len(fields) > 3 else 0.0))

    print(f"Mapping {len(hit_rows)} hits ({len(needed_ids)} unique targets) to full entries...", file=sys.stderr)

    # --- Load only needed entries from mapping (streaming for large JSONL) ---
    seq_id_to_row = load_mapping(mapping_file, target_ids=needed_ids)

    # Group hits by CSV file to avoid re-reading the same file thousands of times
    from collections import defaultdict
    csv_groups = defaultdict(list)  # csv_file → [(query_id, target_id, identity, coverage, row_idx, mapping)]
    for query_id, target_id, identity_val, coverage_val in hit_rows:
        if target_id not in seq_id_to_row:
            continue
        mapping = seq_id_to_row[target_id]
        csv_file = str(mapping["file"])
        row_idx = int(mapping["row_index"])
        csv_groups[csv_file].append((query_id, target_id, identity_val, coverage_val, row_idx, mapping))

    print(f"Reconstructing sequences from {len(csv_groups)} CSV files...", file=sys.stderr)

    results = []
    for csv_i, (csv_file, hits_in_file) in enumerate(csv_groups.items(), 1):
        needed_rows = {h[4] for h in hits_in_file}  # set of row indices needed
        max_row = max(needed_rows)

        # Read CSV once, extracting only needed rows
        row_data = {}
        with CsvDictReader(csv_file) as reader:
            for i, row in enumerate(reader):
                if i in needed_rows:
                    row_data[i] = row
                if i >= max_row:
                    break

        # Build results from cached rows
        for query_id, target_id, identity_val, coverage_val, row_idx, mapping in hits_in_file:
            if row_idx not in row_data:
                continue
            full_row = row_data[row_idx].copy()
            full_row["query_id"] = query_id
            full_row["match_identity"] = identity_val
            full_row["match_coverage"] = coverage_val
            full_row["matched_cdr1"] = mapping.get("cdr1", "")
            full_row["matched_cdr2"] = mapping.get("cdr2", "")
            full_row["matched_cdr3"] = mapping.get("cdr3", "")
            results.append(full_row)

        if csv_i % 10 == 0 or csv_i == len(csv_groups):
            print(f"  Processed {csv_i}/{len(csv_groups)} CSV files ({len(results)} results so far)...", file=sys.stderr)

    if results:
        pd.DataFrame(results).to_csv(output_file, index=False)
        print(f"Found {len(results)} matches. Results saved to: {output_file}", file=sys.stderr)
    else:
        print("No matches found.", file=sys.stderr)

    return results


def _add_search_params(p: argparse.ArgumentParser) -> None:
    """Attach shared MMseqs2 search parameters to an argument parser."""
    p.add_argument("--sensitivity", type=float, default=7.5,
                   help="MMseqs2 sensitivity (1-7.5); lock at 7.5 for short CDR queries")
    p.add_argument("--coverage", type=float, default=0.5,
                   help="Min query-coverage fraction (--cov-mode 2); 0.5 drops ~1%% of hits vs 0.0")
    p.add_argument("--identity", type=float, default=0.0,
                   help="Minimum sequence identity threshold")
    p.add_argument("--evalue", type=float, default=100000.0,
                   help="E-value cutoff; use high values (100000) for large DBs since e-value scales with DB size")
    p.add_argument("--max-seqs", type=int, default=10000,
                   help="Max sequences passed from prefilter stage")
    p.add_argument("--exhaustive-search", action="store_true", default=False,
                   help="Skip k-mer prefilter and do all-vs-all alignment. "
                        "Slower but catches all hits, especially for short CDR queries.")
    p.add_argument("-k", "--kmer-length", type=int, default=0,
                   help="k-mer length for prefilter (0 = auto, default 6 at s=7.5). "
                        "Try 5 for more sensitive short-sequence search.")
    p.add_argument("--temp-dir", help="Temporary directory")


def run_multi_cdr_search(
    cdr1_query: Optional[str],
    cdr2_query: Optional[str],
    cdr3_query: Optional[str],
    cdr1_db: Optional[str],
    cdr2_db: Optional[str],
    cdr3_db: Optional[str],
    cdr1_mapping: Optional[str],
    cdr2_mapping: Optional[str],
    cdr3_mapping: Optional[str],
    output_file: str,
    sensitivity: float = 7.5,
    coverage: float = 0.5,
    identity: float = 0.0,
    evalue: float = 100000.0,
    max_seqs: int = 10000,
    exhaustive_search: bool = False,
    kmer_length: int = 0,
    temp_dir: Optional[str] = None,
) -> List[Dict]:
    """Run independent CDR1/CDR2/CDR3 searches and union the results.

    Each supplied (query, db, mapping) triple is searched independently.
    Results are merged by internal seq_N ID; sequences found by multiple CDR
    searches are deduplicated and annotated with a `source_cdr` column
    (e.g. "cdr3", "cdr1|cdr3") that records which searches retrieved them.

    Returns the merged list of result dicts (also written to output_file).
    """
    if temp_dir is None:
        temp_dir = tempfile.mkdtemp(prefix="mmseqs_multi_")
    else:
        os.makedirs(temp_dir, exist_ok=True)

    searches = [
        ("cdr1", cdr1_query, cdr1_db, cdr1_mapping),
        ("cdr2", cdr2_query, cdr2_db, cdr2_mapping),
        ("cdr3", cdr3_query, cdr3_db, cdr3_mapping),
    ]

    # seq_N_id → {row_data, source_cdrs_set}
    merged: Dict[str, Dict] = {}

    for cdr_label, query, db, mapping in searches:
        if not (query and db and mapping):
            continue
        print(f"\n[multi-search] Searching {cdr_label.upper()} DB ...", file=sys.stderr)
        tmp_output = os.path.join(temp_dir, f"matches_{cdr_label}.csv")
        tmp_sub = os.path.join(temp_dir, cdr_label)
        search_mmseqs_db(
            query_sequences={f"query_{cdr_label}": query},
            db_name=db,
            output_file=tmp_output,
            mapping_file=mapping,
            sensitivity=sensitivity,
            coverage=coverage,
            identity=identity,
            evalue=evalue,
            max_seqs=max_seqs,
            exhaustive_search=exhaustive_search,
            kmer_length=kmer_length,
            temp_dir=tmp_sub,
        )
        if not os.path.exists(tmp_output):
            print(f"  No hits for {cdr_label.upper()}.", file=sys.stderr)
            continue

        sub_df = pd.read_csv(tmp_output)
        for _, row in sub_df.iterrows():
            # Use the original sequence_id (or matched_cdr3 as fallback key)
            # to deduplicate across CDR searches.
            row_dict = row.to_dict()
            # Derive a stable key: sequence_id when present, else a content hash.
            seq_key = str(row_dict.get("sequence_id", id(row_dict)))
            if seq_key in merged:
                merged[seq_key]["source_cdr"] = merged[seq_key]["source_cdr"] + f"|{cdr_label}"
            else:
                row_dict["source_cdr"] = cdr_label
                merged[seq_key] = row_dict

    results = list(merged.values())
    if results:
        out_df = pd.DataFrame(results)
        # Move source_cdr to be the second column (after sequence_id/query_id)
        cols = list(out_df.columns)
        if "source_cdr" in cols:
            cols.remove("source_cdr")
            insert_pos = min(2, len(cols))
            cols.insert(insert_pos, "source_cdr")
            out_df = out_df[cols]
        out_df.to_csv(output_file, index=False)
        print(
            f"\n[multi-search] {len(results)} unique sequences written to: {output_file}",
            file=sys.stderr,
        )
    else:
        print("\n[multi-search] No matches found across any CDR search.", file=sys.stderr)

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="MMseqs2 CDR sequence search")
    subparsers = parser.add_subparsers(dest="command", help="Command")

    create_parser = subparsers.add_parser("create-db", help="Create MMseqs2 database from CSV files")
    create_parser.add_argument("csv_files", nargs="+", help="Input CSV files")
    create_parser.add_argument("--output-db", required=True, help="Output database name")
    create_parser.add_argument("--cdr-type", choices=["all", "cdr1", "cdr2", "cdr3"], default="cdr3", help="Which CDR to index")
    create_parser.add_argument("--temp-dir", help="Temporary directory")

    search_parser = subparsers.add_parser("search", help="Search a single CDR DB")
    search_parser.add_argument("--db", required=True, help="MMseqs2 database name")
    search_parser.add_argument("--mapping", required=True, help="Sequence ID mapping JSON file")
    search_parser.add_argument("--output", required=True, help="Output CSV file")
    search_parser.add_argument("--cdr1", help="CDR1 sequence to search")
    search_parser.add_argument("--cdr2", help="CDR2 sequence to search")
    search_parser.add_argument("--cdr3", help="CDR3 sequence to search")
    _add_search_params(search_parser)

    multi_parser = subparsers.add_parser(
        "multi-search",
        help="Search CDR1/CDR2/CDR3 DBs independently and union the results",
        description=(
            "Runs up to three independent MMseqs2 searches (CDR1, CDR2, CDR3) and merges "
            "all hits into a single matches.csv. Sequences found by multiple searches are "
            "deduplicated; the `source_cdr` column records which searches retrieved each hit "
            "(e.g. 'cdr3', 'cdr1|cdr3'). Build separate DBs with:\n"
            "  create-db *.csv --output-db cdr1_db --cdr-type cdr1\n"
            "  create-db *.csv --output-db cdr2_db --cdr-type cdr2\n"
            "  create-db *.csv --output-db cdr3_db --cdr-type cdr3"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    multi_parser.add_argument("--output", required=True, help="Output merged matches.csv")
    multi_parser.add_argument("--cdr1", help="CDR1 query sequence")
    multi_parser.add_argument("--cdr1-db", help="CDR1 MMseqs2 DB prefix")
    multi_parser.add_argument("--cdr1-mapping", help="CDR1 seq_id_mapping.json")
    multi_parser.add_argument("--cdr2", help="CDR2 query sequence")
    multi_parser.add_argument("--cdr2-db", help="CDR2 MMseqs2 DB prefix")
    multi_parser.add_argument("--cdr2-mapping", help="CDR2 seq_id_mapping.json")
    multi_parser.add_argument("--cdr3", help="CDR3 query sequence")
    multi_parser.add_argument("--cdr3-db", help="CDR3 MMseqs2 DB prefix")
    multi_parser.add_argument("--cdr3-mapping", help="CDR3 seq_id_mapping.json")
    _add_search_params(multi_parser)

    args = parser.parse_args()

    if not check_mmseqs2():
        print("ERROR: MMseqs2 not found (or not runnable on this CPU).", file=sys.stderr)
        print("Try: `which mmseqs` and `mmseqs version` in the same shell.", file=sys.stderr)
        return 1

    if args.command == "create-db":
        mapping_file = create_mmseqs_db(args.csv_files, args.output_db, cdr_type=args.cdr_type, temp_dir=args.temp_dir)
        print(f"\nDatabase created: {args.output_db}")
        print(f"Mapping file: {mapping_file}")
        print("\nTo search, use:")
        print(f"  python3 {sys.argv[0]} search --db {args.output_db} --mapping {mapping_file} --cdr3 <sequence> --output results.csv")
        return 0

    if args.command == "search":
        query_sequences = {}
        if args.cdr3:
            query_sequences["query_cdr3"] = args.cdr3
        if args.cdr1:
            query_sequences["query_cdr1"] = args.cdr1
        if args.cdr2:
            query_sequences["query_cdr2"] = args.cdr2

        if not query_sequences:
            print("ERROR: At least one CDR sequence must be provided (--cdr1, --cdr2, or --cdr3)", file=sys.stderr)
            return 1

        search_mmseqs_db(
            query_sequences,
            args.db,
            args.output,
            args.mapping,
            sensitivity=args.sensitivity,
            coverage=args.coverage,
            identity=args.identity,
            evalue=args.evalue,
            max_seqs=args.max_seqs,
            exhaustive_search=args.exhaustive_search,
            kmer_length=args.kmer_length,
            temp_dir=args.temp_dir,
        )
        return 0

    if args.command == "multi-search":
        # Validate that each provided CDR has a matching db + mapping
        for label in ("cdr1", "cdr2", "cdr3"):
            q = getattr(args, label, None)
            db = getattr(args, f"{label}_db", None)
            mp = getattr(args, f"{label}_mapping", None)
            if any([q, db, mp]) and not all([q, db, mp]):
                print(
                    f"ERROR: --{label}, --{label}-db, and --{label}-mapping must all be "
                    f"provided together (got partial set).",
                    file=sys.stderr,
                )
                return 1

        if not any([args.cdr1, args.cdr2, args.cdr3]):
            print("ERROR: At least one CDR query must be provided.", file=sys.stderr)
            return 1

        run_multi_cdr_search(
            cdr1_query=args.cdr1,
            cdr2_query=args.cdr2,
            cdr3_query=args.cdr3,
            cdr1_db=args.cdr1_db,
            cdr2_db=args.cdr2_db,
            cdr3_db=args.cdr3_db,
            cdr1_mapping=args.cdr1_mapping,
            cdr2_mapping=args.cdr2_mapping,
            cdr3_mapping=args.cdr3_mapping,
            output_file=args.output,
            sensitivity=args.sensitivity,
            coverage=args.coverage,
            identity=args.identity,
            evalue=args.evalue,
            max_seqs=args.max_seqs,
            exhaustive_search=args.exhaustive_search,
            kmer_length=args.kmer_length,
            temp_dir=args.temp_dir,
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
