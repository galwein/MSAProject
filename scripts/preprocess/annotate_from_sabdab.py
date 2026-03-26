#!/usr/bin/env python3
"""
annotate_from_sabdab.py

Query SAbDab for each PDB in a FoldBench-style CSV and annotate with chain-type
information.  Optionally filter to nanobodies only (Lchain == NA → single-domain,
typically VHH).

Usage:
  # Annotate + filter to nanobodies only:
  python3 scripts/preprocess/annotate_from_sabdab.py \
      --input data/interface_antibody_antigen.csv \
      --output data/interface_nanobodies_sabdab.csv \
      --nanobodies-only

  # Also download IMGT-numbered PDB files from SAbDab:
  python3 scripts/preprocess/annotate_from_sabdab.py \
      --input data/interface_antibody_antigen.csv \
      --output data/interface_nanobodies_sabdab.csv \
      --nanobodies-only \
      --download-pdb data/sabdab_pdbs

  # Keep all entries, just add SAbDab columns:
  python3 scripts/preprocess/annotate_from_sabdab.py \
      --input data/interface_antibody_antigen.csv \
      --output data/interface_annotated.csv
"""

import argparse
import csv
import io
import subprocess
import sys
import time
from pathlib import Path

SABDAB_URL = "https://opig.stats.ox.ac.uk/webapps/newsabdab/sabdab/summary/{pdb}/?fmt=tsv"
SABDAB_PDB_URL = "https://opig.stats.ox.ac.uk/webapps/newsabdab/sabdab/pdb/{pdb}/?scheme={scheme}"


def query_sabdab(pdb_code: str) -> list[dict[str, str]]:
    """Return list of SAbDab rows for a given 4-letter PDB code."""
    url = SABDAB_URL.format(pdb=pdb_code.lower())
    result = subprocess.run(
        ["curl", "-sL", "--max-time", "30", url],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return []
    text = result.stdout.strip()
    # SAbDab returns HTML on 404
    if text.startswith("<!") or text.startswith("<html"):
        return []

    reader = csv.DictReader(io.StringIO(text), delimiter="\t")
    return list(reader)


def download_sabdab_pdb(pdb_code: str, out_dir: Path,
                        scheme: str = "imgt") -> bool:
    """Download a numbered PDB from SAbDab. Returns True on success."""
    url = SABDAB_PDB_URL.format(pdb=pdb_code.lower(), scheme=scheme)
    out_file = out_dir / f"{pdb_code.upper()}_{scheme}.pdb"
    if out_file.exists():
        return True
    result = subprocess.run(
        ["curl", "-sL", "--max-time", "30", "-o", str(out_file), url],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        return False
    # Check we got a real PDB, not an HTML error page
    with open(out_file) as f:
        first_line = f.readline()
    if first_line.startswith("<!") or first_line.startswith("<html"):
        out_file.unlink()
        return False
    return True


def is_nanobody(sabdab_row: dict[str, str]) -> bool:
    """A nanobody has no light chain (Lchain is NA or empty)."""
    lchain = sabdab_row.get("Lchain", "").strip()
    return lchain in ("NA", "")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Annotate FoldBench CSV with SAbDab chain-type info.",
    )
    parser.add_argument("--input", "-i", required=True, help="Input FoldBench CSV")
    parser.add_argument("--output", "-o", required=True, help="Output CSV path")
    parser.add_argument("--nanobodies-only", action="store_true",
                        help="Keep only nanobodies (no light chain)")
    parser.add_argument("--download-pdb", metavar="DIR", default=None,
                        help="Download numbered PDB files from SAbDab "
                             "into this directory")
    parser.add_argument("--scheme", default="imgt",
                        choices=["chothia", "imgt", "kabat"],
                        help="Numbering scheme for PDB download (default: imgt)")
    parser.add_argument("--delay", type=float, default=0.5,
                        help="Seconds between API requests (default: 0.5)")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"ERROR: {input_path} not found", file=sys.stderr)
        return 1

    # Read input CSV
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    # Collect unique PDB codes
    pdb_ids = sorted({r["pdb_id"] for r in rows})
    pdb_codes = sorted({pid.split("-")[0].lower() for pid in pdb_ids})

    print(f"Querying SAbDab for {len(pdb_codes)} PDB codes...", file=sys.stderr)

    # Query SAbDab and build lookup: pdb_code → list of sabdab rows
    sabdab_lookup: dict[str, list[dict[str, str]]] = {}
    for i, code in enumerate(pdb_codes, 1):
        sabdab_rows = query_sabdab(code)
        sabdab_lookup[code] = sabdab_rows
        status = f"  [{i}/{len(pdb_codes)}] {code}: {len(sabdab_rows)} entries"
        if sabdab_rows:
            chain_types = []
            for sr in sabdab_rows:
                lc = sr.get("Lchain", "NA").strip()
                ct = "nanobody" if lc in ("NA", "") else "conventional"
                chain_types.append(ct)
            status += f" ({', '.join(chain_types)})"
        else:
            status += " (not in SAbDab)"
        print(status, file=sys.stderr)

        if i < len(pdb_codes):
            time.sleep(args.delay)

    # Match input rows to SAbDab annotations
    out_fieldnames = fieldnames + ["sabdab_Hchain", "sabdab_Lchain",
                                    "heavy_subclass", "light_subclass",
                                    "light_ctype", "heavy_species",
                                    "antigen_species", "is_nanobody"]
    output_rows = []

    for row in rows:
        pdb_code = row["pdb_id"].split("-")[0].lower()
        ab_chain = row.get("antibody_chain", "")
        sabdab_rows = sabdab_lookup.get(pdb_code, [])

        # Try to match by heavy chain ID
        matched = None
        for sr in sabdab_rows:
            if sr.get("Hchain", "").strip() == ab_chain:
                matched = sr
                break

        # If no chain match, try first entry (single-entry PDBs)
        if matched is None and len(sabdab_rows) == 1:
            matched = sabdab_rows[0]

        if matched:
            nanobody = is_nanobody(matched)
            row["sabdab_Hchain"] = matched.get("Hchain", "").strip()
            row["sabdab_Lchain"] = matched.get("Lchain", "").strip()
            row["heavy_subclass"] = matched.get("heavy_subclass", "").strip()
            row["light_subclass"] = matched.get("light_subclass", "").strip()
            row["light_ctype"] = matched.get("light_ctype", "").strip()
            row["heavy_species"] = matched.get("heavy_species", "").strip()
            row["antigen_species"] = matched.get("antigen_species", "").strip()
            row["is_nanobody"] = str(nanobody)
        else:
            for col in out_fieldnames[len(fieldnames):]:
                row[col] = ""
            row["is_nanobody"] = ""
            if not sabdab_rows:
                print(f"  WARNING: {row['pdb_id']} not found in SAbDab",
                      file=sys.stderr)
            else:
                print(f"  WARNING: {row['pdb_id']} chain {ab_chain} not matched "
                      f"in SAbDab (available: "
                      f"{[s.get('Hchain','?') for s in sabdab_rows]})",
                      file=sys.stderr)

        if args.nanobodies_only:
            if row.get("is_nanobody") == "True":
                output_rows.append(row)
        else:
            output_rows.append(row)

    # Write output
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    print(f"\nWrote {len(output_rows)} rows to {output_path}", file=sys.stderr)
    if args.nanobodies_only:
        total_nanobodies = sum(1 for r in rows
                               if r.get("is_nanobody") == "True")
        print(f"  (nanobodies: {total_nanobodies} rows out of {len(rows)} total)",
              file=sys.stderr)

    # Download PDB files if requested
    if args.download_pdb:
        pdb_dir = Path(args.download_pdb)
        pdb_dir.mkdir(parents=True, exist_ok=True)
        download_codes = sorted({r["pdb_id"].split("-")[0].lower()
                                  for r in output_rows})
        print(f"\nDownloading {len(download_codes)} PDB files "
              f"({args.scheme} numbering) to {pdb_dir}...", file=sys.stderr)
        ok, fail = 0, 0
        for i, code in enumerate(download_codes, 1):
            success = download_sabdab_pdb(code, pdb_dir, scheme=args.scheme)
            status = "ok" if success else "FAILED"
            print(f"  [{i}/{len(download_codes)}] {code.upper()}: {status}",
                  file=sys.stderr)
            if success:
                ok += 1
            else:
                fail += 1
            if i < len(download_codes):
                time.sleep(args.delay)
        print(f"Downloads complete: {ok} succeeded, {fail} failed",
              file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
