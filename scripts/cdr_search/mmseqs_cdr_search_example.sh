#!/bin/bash
# Example usage of mmseqs_cdr_search.py

# Example 1: Create a database from CSV files
# This creates an MMseqs2 database indexed by CDR3 sequences
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 "$SCRIPT_DIR/mmseqs_cdr_search.py" create-db \
    ~/Downloads/SRR3544217_1_Heavy_Bulk.csv \
    --output-db cdr3_db \
    --cdr-type cdr3

# This will create:
# - cdr3_db (MMseqs2 database files)
# - seq_id_mapping.json (maps sequence IDs back to CSV rows)

# Example 2: Search for a specific CDR3 sequence
python3 "$SCRIPT_DIR/mmseqs_cdr_search.py" search \
    --db cdr3_db \
    --mapping seq_id_mapping.json \
    --cdr3 "ATTPRGSWYPWSPYDYW" \
    --output matches.csv \
    --sensitivity 7.5 \
    --coverage 0.8 \
    --identity 0.5

# Example 3: Search with multiple CSV files
# First create database from multiple files
python3 "$SCRIPT_DIR/mmseqs_cdr_search.py" create-db \
    ~/Downloads/SRR3544217_1_Heavy_Bulk.csv \
    ~/Downloads/other_file.csv \
    --output-db combined_cdr3_db \
    --cdr-type cdr3

# Then search
python3 "$SCRIPT_DIR/mmseqs_cdr_search.py" search \
    --db combined_cdr3_db \
    --mapping seq_id_mapping.json \
    --cdr3 "YOUR_CDR3_SEQUENCE" \
    --output results.csv

# Example 4: Search by all CDRs combined
# Create database with all CDRs
python3 "$SCRIPT_DIR/mmseqs_cdr_search.py" create-db \
    ~/Downloads/SRR3544217_1_Heavy_Bulk.csv \
    --output-db all_cdrs_db \
    --cdr-type all

# Note: When searching with --cdr-type all, you need to provide all three CDRs
# The script will combine them with separators
