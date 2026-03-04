# MMseqs2 CDR Sequence Search

This script allows you to search antibody CDR sequences using MMseqs2 and retrieve full entries from your CSV files.

## Prerequisites

1. **MMseqs2** must be installed and available in your PATH
   - Installation: https://github.com/soedinglab/MMseqs2
   - Verify: `mmseqs version`

2. **Python packages**: pandas

## Workflow

### Step 1: Create MMseqs2 Database

Create a searchable database from your CSV files:

```bash
python3 mmseqs_cdr_search.py create-db \
    ~/Downloads/SRR3544217_1_Heavy_Bulk.csv \
    --output-db cdr3_db \
    --cdr-type cdr3
```

**Options:**
- `--cdr-type`: Which CDR to index (`cdr1`, `cdr2`, `cdr3`, or `all`)
  - `cdr3` (default): Most commonly used, fastest
  - `all`: Combines all three CDRs (slower but more specific)

**Output:**
- `cdr3_db*`: MMseqs2 database files
- `seq_id_mapping.json`: Maps sequence IDs back to CSV rows (needed for retrieval)

### Step 2: Search for CDR Sequences

Search for specific CDR sequences:

```bash
python3 mmseqs_cdr_search.py search \
    --db cdr3_db \
    --mapping seq_id_mapping.json \
    --cdr3 "ATTPRGSWYPWSPYDYW" \
    --output matches.csv \
    --sensitivity 7.5 \
    --coverage 0.8 \
    --identity 0.5
```

**Search Options:**
- `--cdr1`, `--cdr2`, `--cdr3`: CDR sequences to search (at least one required)
- `--sensitivity`: MMseqs2 sensitivity (1-7.5, default: 7.5)
  - Higher = more sensitive but slower
  - 7.5 = very sensitive (recommended for short sequences)
- `--coverage`: Minimum coverage threshold (0.0-1.0, default: 0.8)
- `--identity`: Minimum identity threshold (0.0-1.0, default: 0.0)

**Output:**
- `matches.csv`: Full CSV entries for all matches, with additional columns:
  - `query_id`: The query sequence ID
  - `match_identity`: Sequence identity (0-1)
  - `match_coverage`: Coverage (0-1)
  - `matched_cdr1`, `matched_cdr2`, `matched_cdr3`: The matched CDR sequences

## Examples

### Example 1: Search by CDR3 only

```bash
# Create database
python3 mmseqs_cdr_search.py create-db \
    data/*.csv \
    --output-db all_cdr3_db \
    --cdr-type cdr3

# Search
python3 mmseqs_cdr_search.py search \
    --db all_cdr3_db \
    --mapping seq_id_mapping.json \
    --cdr3 "YOUR_CDR3_SEQUENCE" \
    --output results.csv
```

### Example 2: Multiple CSV files

```bash
python3 mmseqs_cdr_search.py create-db \
    file1.csv file2.csv file3.csv \
    --output-db combined_db \
    --cdr-type cdr3
```

### Example 3: More lenient search (lower thresholds)

```bash
python3 mmseqs_cdr_search.py search \
    --db cdr3_db \
    --mapping seq_id_mapping.json \
    --cdr3 "ATTPRGSWYPWSPYDYW" \
    --output matches.csv \
    --coverage 0.5 \
    --identity 0.3
```

## CSV File Format

The script expects CSV files with columns:
- `cdr1_aa`: CDR1 amino acid sequence
- `cdr2_aa`: CDR2 amino acid sequence  
- `cdr3_aa`: CDR3 amino acid sequence

The script can handle CSV files with:
- A JSON metadata row as the first line (automatically skipped)
- Standard CSV format

## Tips

1. **CDR3 is usually sufficient** for most searches (most variable region)
2. **Use `--cdr-type all`** if you need to match all three CDRs together
3. **Adjust sensitivity** based on your needs:
   - 7.5: Very sensitive, finds distant homologs (slower)
   - 5.0: Balanced (faster)
   - 1.0: Fast but less sensitive
4. **Coverage and identity** help filter results:
   - High coverage (0.8+): Matches cover most of the query
   - High identity (0.7+): Very similar sequences
   - Lower thresholds: More matches, including partial/distant ones

## Troubleshooting

**"MMseqs2 not found"**
- Install MMseqs2 and ensure it's in your PATH
- Test with: `mmseqs version`

**"Could not find CDR columns"**
- Check that your CSV has `cdr1_aa`, `cdr2_aa`, `cdr3_aa` columns
- The script looks for columns containing "cdr" and "aa" (case-insensitive)

**"No matches found"**
- Try lowering `--coverage` and `--identity` thresholds
- Increase `--sensitivity` (up to 7.5)
- Verify your query sequence is correct
