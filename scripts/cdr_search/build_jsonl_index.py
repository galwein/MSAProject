#!/usr/bin/env python3
"""Build byte-offset index for large JSONL mapping files.

Creates a binary .idx file where entry N is the byte offset of line N
in the JSONL file (8-byte little-endian unsigned long). This enables
O(1) lookups: read offset from index → seek in JSONL → read one line.

Usage:
    python3 build_jsonl_index.py mmseqs_cdr_db/cdr3_1984csv_mapping.jsonl

Creates: mmseqs_cdr_db/cdr3_1984csv_mapping.jsonl.idx
"""

import struct
import sys
import time
from pathlib import Path


def build_index(jsonl_path: str) -> str:
    """Build byte-offset index for a JSONL file. Returns index path."""
    idx_path = jsonl_path + ".idx"
    jsonl_size = Path(jsonl_path).stat().st_size

    print(f"Building index for: {jsonl_path}")
    print(f"  File size: {jsonl_size / (1024**3):.2f} GB")

    start = time.time()
    offsets = []
    offset = 0

    with open(jsonl_path, "rb") as f:
        while True:
            offsets.append(offset)
            line = f.readline()
            if not line:
                offsets.pop()  # Remove the last one (EOF)
                break
            offset += len(line)

    elapsed = time.time() - start
    print(f"  Lines indexed: {len(offsets):,}")
    print(f"  Time: {elapsed:.1f}s ({jsonl_size / elapsed / (1024**2):.0f} MB/s)")

    # Write binary index (array of uint64 offsets)
    with open(idx_path, "wb") as f:
        for off in offsets:
            f.write(struct.pack("<Q", off))

    idx_size = Path(idx_path).stat().st_size
    print(f"  Index: {idx_path} ({idx_size / (1024**2):.0f} MB)")
    return idx_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 build_jsonl_index.py <file.jsonl> [file2.jsonl ...]")
        sys.exit(1)

    for path in sys.argv[1:]:
        build_index(path)
        print()
