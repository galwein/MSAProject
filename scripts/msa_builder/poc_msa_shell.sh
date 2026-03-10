#!/bin/bash
# poc_msa_shell.sh
#
# Proof-of-concept: compare CDR3 search results between the existing CDR3-only
# DB and the full-seq VH DB, both queried with the same CDR3 sequence.
# Also runs result2msa on the full-seq results to inspect A3M output quality.
#
# Assumes the full-seq DB is already built at $FULLSEQ_DB (by poc_db_comparison.py).
#
# Usage:
#   bash scripts/msa_builder/poc_msa_shell.sh \
#       --fullseq-db  poc/fullseq_db \
#       --cdr3-db     mmseqs_cdr_db/cdr3_db_all \
#       --cdr3-query  "ARAGEGRSWYPGYYYGMDY" \
#       --workdir     poc/shell_poc
#
# Optional:
#   --coverage 0.0        (default: 0.0 — no min coverage, find anything)
#   --identity 0.0        (default: 0.0)
#   --sensitivity 7.5     (default: 7.5)
#   --evalue 100          (default: 100 — very permissive, tighten after first run)

set -e

# ── defaults ────────────────────────────────────────────────────────────────
FULLSEQ_DB=""
CDR3_DB=""
CDR3_QUERY=""
WORKDIR="poc/shell_poc"
COVERAGE="0.0"
IDENTITY="0.0"
SENSITIVITY="7.5"
EVALUE="100"

# ── arg parsing ─────────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case $1 in
        --fullseq-db)   FULLSEQ_DB="$2";   shift 2 ;;
        --cdr3-db)      CDR3_DB="$2";      shift 2 ;;
        --cdr3-query)   CDR3_QUERY="$2";   shift 2 ;;
        --workdir)      WORKDIR="$2";      shift 2 ;;
        --coverage)     COVERAGE="$2";     shift 2 ;;
        --identity)     IDENTITY="$2";     shift 2 ;;
        --sensitivity)  SENSITIVITY="$2";  shift 2 ;;
        --evalue)       EVALUE="$2";       shift 2 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

if [[ -z "$FULLSEQ_DB" || -z "$CDR3_QUERY" ]]; then
    echo "Usage: $0 --fullseq-db <db> --cdr3-query <seq> [--cdr3-db <db>] [options]"
    exit 1
fi

mkdir -p "$WORKDIR"

echo "=========================================="
echo "POC: CDR3 DB vs Full-seq DB comparison"
echo "=========================================="
echo "Full-seq DB  : $FULLSEQ_DB"
echo "CDR3 DB      : ${CDR3_DB:-(not provided — skipping CDR3 DB search)}"
echo "CDR3 query   : $CDR3_QUERY"
echo "Sensitivity  : $SENSITIVITY"
echo "Coverage     : $COVERAGE"
echo "Identity     : $IDENTITY"
echo "E-value      : $EVALUE"
echo "Workdir      : $WORKDIR"
echo ""

# ── Step 1: write query FASTA and build query DB ─────────────────────────────
echo "[1/5] Building query DB ..."
QUERY_FASTA="$WORKDIR/query.fasta"
QUERY_DB="$WORKDIR/query_db"
printf ">query_cdr3\n%s\n" "$CDR3_QUERY" > "$QUERY_FASTA"
mmseqs createdb "$QUERY_FASTA" "$QUERY_DB" --dbtype 1   # 1 = amino acid

# ── Step 2a: CDR3 DB search (optional comparison) ────────────────────────────
if [[ -n "$CDR3_DB" ]]; then
    echo "[2a/5] Searching CDR3-only DB (comparison) ..."
    CDR3_RESULT_DB="$WORKDIR/cdr3_result_db"
    CDR3_HITS_TSV="$WORKDIR/cdr3_hits.tsv"
    CDR3_TMP="$WORKDIR/cdr3_tmp"
    mkdir -p "$CDR3_TMP"

    mmseqs search \
        "$QUERY_DB" "$CDR3_DB" "$CDR3_RESULT_DB" "$CDR3_TMP" \
        -s "$SENSITIVITY" \
        --min-seq-id "$IDENTITY" \
        --cov-mode 1 \
        -c "$COVERAGE" \
        -e "$EVALUE" \
        --max-seqs 10000

    mmseqs convertalis \
        "$QUERY_DB" "$CDR3_DB" "$CDR3_RESULT_DB" "$CDR3_HITS_TSV" \
        --format-output "query,target,pident,qcov,tcov,evalue,bits"

    N_CDR3_HITS=$(wc -l < "$CDR3_HITS_TSV")
    echo "  CDR3 DB hits: $N_CDR3_HITS"
fi

# ── Step 2b: full-seq DB search ───────────────────────────────────────────────
echo "[2b/5] Searching full-seq DB ..."
RESULT_DB="$WORKDIR/result_db"
TMP_DIR="$WORKDIR/tmp"
mkdir -p "$TMP_DIR"

mmseqs search \
    "$QUERY_DB" "$FULLSEQ_DB" "$RESULT_DB" "$TMP_DIR" \
    -s "$SENSITIVITY" \
    --min-seq-id "$IDENTITY" \
    --cov-mode 1 \
    -c "$COVERAGE" \
    -e "$EVALUE" \
    --max-seqs 10000

# ── Step 3: convert hits to TSV ───────────────────────────────────────────────
echo "[3/5] Converting results to TSV ..."
HITS_TSV="$WORKDIR/hits.tsv"
mmseqs convertalis \
    "$QUERY_DB" "$FULLSEQ_DB" "$RESULT_DB" "$HITS_TSV" \
    --format-output "query,target,pident,qcov,tcov,evalue,bits,tlen,tseq"

N_HITS=$(wc -l < "$HITS_TSV")
echo ""
echo "  Full-seq DB hits: $N_HITS"

# ── Comparison summary ────────────────────────────────────────────────────────
if [[ -n "$CDR3_DB" ]]; then
    echo ""
    echo "=========================================="
    echo "HIT COUNT COMPARISON"
    echo "=========================================="
    echo "  CDR3-only DB : $N_CDR3_HITS hits"
    echo "  Full-seq DB  : $N_HITS hits"
    echo ""

    # Find IDs in common (column 2 = target ID in both TSVs)
    awk '{print $2}' "$CDR3_HITS_TSV" | sort > "$WORKDIR/cdr3_ids.txt"
    awk '{print $2}' "$HITS_TSV"      | sort > "$WORKDIR/fullseq_ids.txt"
    N_BOTH=$(comm -12 "$WORKDIR/cdr3_ids.txt" "$WORKDIR/fullseq_ids.txt" | wc -l)
    N_ONLY_CDR3=$(comm -23 "$WORKDIR/cdr3_ids.txt" "$WORKDIR/fullseq_ids.txt" | wc -l)
    N_ONLY_FULL=$(comm -13 "$WORKDIR/cdr3_ids.txt" "$WORKDIR/fullseq_ids.txt" | wc -l)
    echo "  Shared IDs (in both)    : $N_BOTH"
    echo "  Only in CDR3 DB         : $N_ONLY_CDR3"
    echo "  Only in full-seq DB     : $N_ONLY_FULL"
    echo ""
    if [[ "$N_CDR3_HITS" -gt 0 ]]; then
        PCT=$(awk "BEGIN {printf \"%.1f\", 100*$N_BOTH/$N_CDR3_HITS}")
        echo "  Overlap: $PCT% of CDR3 DB hits are also found in full-seq DB"
    fi
fi

echo ""
if [[ "$N_HITS" -eq 0 ]]; then
    echo "  No hits — try lowering --coverage or --evalue."
    echo "  Skipping result2msa."
    exit 0
fi

echo "  Top 5 hits (target, pident, qcov, evalue):"
awk -F'\t' '{printf "    %-20s  pident=%-6s  qcov=%-5s  evalue=%s\n", $2, $3, $4, $6}' "$HITS_TSV" | head -5
echo ""

# Show target sequence lengths (column 8 = tlen)
echo "  Target sequence length distribution:"
awk -F'\t' '{print $8}' "$HITS_TSV" | sort -n | awk '
    BEGIN {n=0; sum=0; min=999999; max=0}
    {n++; sum+=$1; if($1<min)min=$1; if($1>max)max=$1}
    END {printf "    n=%d  min=%d  max=%d  mean=%.0f\n", n, min, max, sum/n}
'
echo ""

# ── Step 4: result2msa ────────────────────────────────────────────────────────
echo "[4/5] Running result2msa ..."
MSA_DB="$WORKDIR/msa_db"

mmseqs result2msa \
    "$QUERY_DB" "$FULLSEQ_DB" "$RESULT_DB" "$MSA_DB" \
    --msa-format-mode 3   # A3M format with full target sequences

# ── Step 5: extract A3M ───────────────────────────────────────────────────────
echo "[5/5] Extracting A3M ..."
A3M_FILE="$WORKDIR/result2msa.a3m"

# result2msa with --msa-format-mode 3 writes an MMseqs2 sequence DB
# Use convert2fasta to extract the A3M content
if mmseqs convert2fasta "$MSA_DB" "$A3M_FILE" 2>/dev/null; then
    echo "  Converted via convert2fasta."
else
    # Fallback: some MMseqs2 versions write plain A3M directly
    cp "$MSA_DB" "$A3M_FILE" 2>/dev/null || true
fi

echo ""
echo "=========================================="
echo "A3M ANALYSIS"
echo "=========================================="

N_SEQS=$(grep -c "^>" "$A3M_FILE" 2>/dev/null || echo 0)
echo "  Sequences in A3M : $N_SEQS"
echo ""

echo "  First header (query row):"
grep "^>" "$A3M_FILE" | head -1

echo ""
echo "  First sequence (query row, first 80 chars):"
awk '/^>/{if(found)exit; found=1; next} found{print substr($0,1,80); exit}' "$A3M_FILE"

echo ""
echo "  Sample hit headers (2-6):"
grep "^>" "$A3M_FILE" | sed -n '2,6p'

echo ""
echo "  Hit sequence lengths (gaps excluded):"
awk '
    /^>/ { if (seq != "") {
                gsub(/[a-z\-]/, "", seq)   # remove gaps and lowercase (insertions)
                gsub(/\./, "", seq)
                lengths[++n] = length(seq)
           }
           seq = ""
           next
    }
    { seq = seq $0 }
    END {
        if (seq != "") { gsub(/[a-z\-]/, "", seq); gsub(/\./, "", seq); lengths[++n] = length(seq) }
        if (n <= 1) { print "    (only query sequence, no hits)"; exit }
        min=lengths[2]; max=lengths[2]; sum=0
        for (i=2; i<=n; i++) { sum+=lengths[i]; if(lengths[i]<min)min=lengths[i]; if(lengths[i]>max)max=lengths[i] }
        printf "    n=%d  min=%d  max=%d  mean=%.0f\n", n-1, min, max, sum/(n-1)
        if (sum/(n-1) > 80)
            print "    => Full-length sequences! result2msa works without mafft."
        else
            print "    => Short sequences (CDR3 region only). mafft still needed for full-length MSA."
    }
' "$A3M_FILE"

echo ""
echo "  A3M written to: $A3M_FILE"
echo "  Full hits TSV : $HITS_TSV"
