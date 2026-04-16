#!/bin/bash
#SBATCH --job-name=kmer_cmp
#SBATCH --mem=16G
#SBATCH --cpus-per-task=4
#SBATCH --time=04:00:00
#SBATCH --output=mmseqs_cdr_db/kmer_cmp_%j.out
#SBATCH --error=mmseqs_cdr_db/kmer_cmp_%j.err
#SBATCH --constraint=avx2

umask 003

source /sci/labs/dina/bshor/projects/af_combdock/tools/conda_install/miniconda3/etc/profile.d/conda.sh
conda activate /cs/labs/dina/galwein/rmsd_env_py39

SCRIPT="scripts/cdr_search/mmseqs_cdr_search.py"
OUTDIR="mmseqs_cdr_db/kmer_comparison"
mkdir -p "$OUTDIR"

# Test query: 7ox1_0
CDR1="GGSITTGYYA"
CDR2="IARDGST"
CDR3="ARAGEGRSWYPGYYYGMDY"

# --- CDR3 ---
echo "=============================="
echo "CDR3: k=auto (default=6)"
echo "=============================="
python3 $SCRIPT search \
    --db mmseqs_cdr_db/cdr3_db_all \
    --mapping mmseqs_cdr_db/cdr3_mapping.json \
    --cdr3 "$CDR3" \
    --output "$OUTDIR/cdr3_k_auto.csv" \
    --coverage 0.0 --temp-dir "$OUTDIR/tmp_cdr3_auto"
echo "CDR3 k=auto hits: $(tail -n +2 "$OUTDIR/cdr3_k_auto.csv" 2>/dev/null | wc -l)"

echo "=============================="
echo "CDR3: k=5"
echo "=============================="
python3 $SCRIPT search \
    --db mmseqs_cdr_db/cdr3_db_all \
    --mapping mmseqs_cdr_db/cdr3_mapping.json \
    --cdr3 "$CDR3" \
    --output "$OUTDIR/cdr3_k5.csv" \
    --coverage 0.0 -k 5 --temp-dir "$OUTDIR/tmp_cdr3_k5"
echo "CDR3 k=5 hits: $(tail -n +2 "$OUTDIR/cdr3_k5.csv" 2>/dev/null | wc -l)"

# --- CDR1 (check if DB exists first) ---
if [ -f mmseqs_cdr_db/cdr1_db ]; then
    echo "=============================="
    echo "CDR1: k=auto (default)"
    echo "=============================="
    python3 $SCRIPT search \
        --db mmseqs_cdr_db/cdr1_db \
        --mapping mmseqs_cdr_db/cdr1_mapping.json \
        --cdr1 "$CDR1" \
        --output "$OUTDIR/cdr1_k_auto.csv" \
        --coverage 0.0 --temp-dir "$OUTDIR/tmp_cdr1_auto"
    echo "CDR1 k=auto hits: $(tail -n +2 "$OUTDIR/cdr1_k_auto.csv" 2>/dev/null | wc -l)"

    echo "=============================="
    echo "CDR1: k=5"
    echo "=============================="
    python3 $SCRIPT search \
        --db mmseqs_cdr_db/cdr1_db \
        --mapping mmseqs_cdr_db/cdr1_mapping.json \
        --cdr1 "$CDR1" \
        --output "$OUTDIR/cdr1_k5.csv" \
        --coverage 0.0 -k 5 --temp-dir "$OUTDIR/tmp_cdr1_k5"
    echo "CDR1 k=5 hits: $(tail -n +2 "$OUTDIR/cdr1_k5.csv" 2>/dev/null | wc -l)"
else
    echo "SKIP: cdr1_db not found. Run build_cdr_dbs.sh first."
fi

# --- CDR2 (check if DB exists first) ---
if [ -f mmseqs_cdr_db/cdr2_db ]; then
    echo "=============================="
    echo "CDR2: k=auto (default)"
    echo "=============================="
    python3 $SCRIPT search \
        --db mmseqs_cdr_db/cdr2_db \
        --mapping mmseqs_cdr_db/cdr2_mapping.json \
        --cdr2 "$CDR2" \
        --output "$OUTDIR/cdr2_k_auto.csv" \
        --coverage 0.0 --temp-dir "$OUTDIR/tmp_cdr2_auto"
    echo "CDR2 k=auto hits: $(tail -n +2 "$OUTDIR/cdr2_k_auto.csv" 2>/dev/null | wc -l)"

    echo "=============================="
    echo "CDR2: k=5"
    echo "=============================="
    python3 $SCRIPT search \
        --db mmseqs_cdr_db/cdr2_db \
        --mapping mmseqs_cdr_db/cdr2_mapping.json \
        --cdr2 "$CDR2" \
        --output "$OUTDIR/cdr2_k5.csv" \
        --coverage 0.0 -k 5 --temp-dir "$OUTDIR/tmp_cdr2_k5"
    echo "CDR2 k=5 hits: $(tail -n +2 "$OUTDIR/cdr2_k5.csv" 2>/dev/null | wc -l)"
else
    echo "SKIP: cdr2_db not found. Run build_cdr_dbs.sh first."
fi

# --- Summary ---
echo ""
echo "=============================="
echo "SUMMARY"
echo "=============================="
for cdr in cdr1 cdr2 cdr3; do
    auto_file="$OUTDIR/${cdr}_k_auto.csv"
    k5_file="$OUTDIR/${cdr}_k5.csv"
    auto_n=$(tail -n +2 "$auto_file" 2>/dev/null | wc -l)
    k5_n=$(tail -n +2 "$k5_file" 2>/dev/null | wc -l)
    echo "$cdr:  k=auto=$auto_n  k=5=$k5_n  delta=$((k5_n - auto_n))"
done
