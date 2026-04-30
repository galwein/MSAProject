#!/usr/bin/env python3
"""Generate presentation charts from benchAbsGray result CSVs."""

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import os

# Style
plt.rcParams.update({
    'font.family': 'Arial',
    'font.size': 14,
    'axes.spines.top': False,
    'axes.spines.right': False,
    'figure.facecolor': 'white',
    'axes.facecolor': 'white',
    'savefig.facecolor': 'white',
    'savefig.dpi': 300,
})

NAVY = '#1F4E79'
ACCENT = '#2E75B6'
BODY = '#2D2D2D'
MUTED = '#777777'
HIGHLIGHT_GREEN = '#27AE60'
HIGHLIGHT_RED = '#E74C3C'

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data', 'benchAbsGray', 'results')
OUT_DIR = os.path.join(os.path.dirname(__file__), 'figures')
os.makedirs(OUT_DIR, exist_ok=True)

# Load data
fulldb = pd.read_csv(os.path.join(DATA_DIR, 'rmsd_fulldb.csv'))
k6 = pd.read_csv(os.path.join(DATA_DIR, 'nb_alone_k6_min10_with_templates_rmsd.csv'))
k5 = pd.read_csv(os.path.join(DATA_DIR, 'nb_alone_k5_min10_with_templates_rmsd.csv'))
exhaustive = pd.read_csv(os.path.join(DATA_DIR, 'nb_alone_exhaustive_min10_with_templates_rmsd.csv'))

# ── Chart 1: Scatter plot — Baseline vs k=6 CDR3 RMSD ──
merged = fulldb.merge(k6, on='pdb_id', suffixes=('_base', '_k6'))
n_shared = len(merged)

fig, ax = plt.subplots(figsize=(7, 6))
max_val = max(merged['cdr3_ca_rmsd_base'].max(), merged['cdr3_ca_rmsd_k6'].max()) + 1

# Diagonal line
ax.plot([0, max_val], [0, max_val], 'k--', alpha=0.3, lw=1.2, zorder=1)

# Color by improvement
improved = merged['cdr3_ca_rmsd_k6'] < merged['cdr3_ca_rmsd_base']
worsened = merged['cdr3_ca_rmsd_k6'] > merged['cdr3_ca_rmsd_base']

ax.scatter(merged.loc[improved, 'cdr3_ca_rmsd_base'],
           merged.loc[improved, 'cdr3_ca_rmsd_k6'],
           c=HIGHLIGHT_GREEN, s=70, alpha=0.8, edgecolors='white', linewidths=0.5,
           label=f'Improved ({improved.sum()})', zorder=2)
ax.scatter(merged.loc[worsened, 'cdr3_ca_rmsd_base'],
           merged.loc[worsened, 'cdr3_ca_rmsd_k6'],
           c=HIGHLIGHT_RED, s=70, alpha=0.8, edgecolors='white', linewidths=0.5,
           label=f'Worsened ({worsened.sum()})', zorder=2)

# Label outliers (large delta)
delta = merged['cdr3_ca_rmsd_k6'] - merged['cdr3_ca_rmsd_base']
outliers = merged[delta.abs() > 1.5]
for _, row in outliers.iterrows():
    ax.annotate(row['pdb_id'], (row['cdr3_ca_rmsd_base'], row['cdr3_ca_rmsd_k6']),
                fontsize=8, color=MUTED, ha='left', va='bottom',
                xytext=(4, 4), textcoords='offset points')

ax.set_xlabel('Baseline CDR3 Cα RMSD (Å)', fontsize=14, color=BODY)
ax.set_ylabel('Custom MSA (k=6) CDR3 Cα RMSD (Å)', fontsize=14, color=BODY)
ax.set_xlim(0, max_val)
ax.set_ylim(0, max_val)
ax.legend(loc='upper left', frameon=True, fancybox=False, edgecolor=MUTED, fontsize=11)
ax.set_aspect('equal')

# Add summary stats
mean_base = merged['cdr3_ca_rmsd_base'].mean()
mean_k6 = merged['cdr3_ca_rmsd_k6'].mean()
median_base = merged['cdr3_ca_rmsd_base'].median()
median_k6 = merged['cdr3_ca_rmsd_k6'].median()
ax.text(0.97, 0.03,
        f'n = {n_shared} shared targets\n'
        f'Mean: {mean_base:.2f} → {mean_k6:.2f} Å\n'
        f'Median: {median_base:.2f} → {median_k6:.2f} Å',
        transform=ax.transAxes, fontsize=10, color=MUTED,
        va='bottom', ha='right',
        bbox=dict(boxstyle='round,pad=0.4', facecolor='#F5F5F5', edgecolor=MUTED, alpha=0.8))

plt.tight_layout()
fig.savefig(os.path.join(OUT_DIR, 'scatter_baseline_vs_k6.png'))
plt.close()
print(f"[1/3] Scatter plot saved ({n_shared} shared targets)")

# ── Chart 2: Bar chart — Mean CDR3 RMSD by method (shared targets only) ──
# Merge all four on shared targets
shared_ids = set(fulldb['pdb_id']) & set(k6['pdb_id']) & set(k5['pdb_id']) & set(exhaustive['pdb_id'])
shared_ids = sorted(shared_ids)

methods = {
    'Baseline\n(full DB)': fulldb[fulldb['pdb_id'].isin(shared_ids)].set_index('pdb_id').loc[shared_ids, 'cdr3_ca_rmsd'],
    'k = 6': k6[k6['pdb_id'].isin(shared_ids)].set_index('pdb_id').loc[shared_ids, 'cdr3_ca_rmsd'],
    'k = 5': k5[k5['pdb_id'].isin(shared_ids)].set_index('pdb_id').loc[shared_ids, 'cdr3_ca_rmsd'],
    'Exhaustive': exhaustive[exhaustive['pdb_id'].isin(shared_ids)].set_index('pdb_id').loc[shared_ids, 'cdr3_ca_rmsd'],
}

means = {k: v.mean() for k, v in methods.items()}
medians = {k: v.median() for k, v in methods.items()}
stds = {k: v.std() for k, v in methods.items()}

fig, ax = plt.subplots(figsize=(7, 5))
x = np.arange(len(means))
colors = [MUTED, ACCENT, '#5DADE2', '#85C1E9']
bars = ax.bar(x, list(means.values()), yerr=list(stds.values()),
              capsize=5, color=colors, edgecolor='white', linewidth=1.5, width=0.6)

# Add value labels
for bar, val, med in zip(bars, means.values(), medians.values()):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.15,
            f'{val:.2f}', ha='center', va='bottom', fontsize=11, color=BODY, fontweight='bold')
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() - 0.3,
            f'med: {med:.2f}', ha='center', va='top', fontsize=9, color='white')

ax.set_xticks(x)
ax.set_xticklabels(list(means.keys()), fontsize=12)
ax.set_ylabel('CDR3 Cα RMSD (Å)', fontsize=14, color=BODY)
ax.set_ylim(0, max(means.values()) + max(stds.values()) + 1)

n_shared_all = len(shared_ids)
ax.text(0.97, 0.97, f'n = {n_shared_all} shared targets\nError bars: ±1 SD',
        transform=ax.transAxes, fontsize=10, color=MUTED,
        va='top', ha='right')

plt.tight_layout()
fig.savefig(os.path.join(OUT_DIR, 'bar_mean_rmsd_by_method.png'))
plt.close()
print(f"[2/3] Bar chart saved ({n_shared_all} shared targets)")

# ── Chart 3: Winners pie / summary for the comparison across all 69 targets ──
compare = pd.read_csv(os.path.join(DATA_DIR, 'compare_fulldb_k6_k5_exhaustive_winners.csv'))

# Count best_rmsd_run winners
winner_counts = compare['best_rmsd_run'].value_counts()
labels_map = {
    'fulldb': 'Baseline',
    'nanodb_k6_tpl': 'k = 6',
    'nanodb_k5_tpl': 'k = 5',
    'nanodb_exhaustive_tpl': 'Exhaustive',
}

fig, ax = plt.subplots(figsize=(7, 5))
labels = [labels_map.get(k, k) for k in winner_counts.index]
values = winner_counts.values
pie_colors = []
for k in winner_counts.index:
    if k == 'fulldb':
        pie_colors.append(MUTED)
    elif k == 'nanodb_k6_tpl':
        pie_colors.append(ACCENT)
    elif k == 'nanodb_k5_tpl':
        pie_colors.append('#5DADE2')
    else:
        pie_colors.append('#85C1E9')

wedges, texts, autotexts = ax.pie(values, labels=labels, autopct='%1.0f%%',
                                   colors=pie_colors, startangle=90,
                                   textprops={'fontsize': 13, 'color': BODY})
for at in autotexts:
    at.set_fontsize(12)
    at.set_fontweight('bold')

ax.set_title(f'Best CDR3 RMSD per target (n = {len(compare)})', fontsize=14, color=NAVY, pad=15)
plt.tight_layout()
fig.savefig(os.path.join(OUT_DIR, 'pie_winners.png'))
plt.close()
print(f"[3/3] Winners pie saved ({len(compare)} targets)")

print("\nAll charts generated in", OUT_DIR)
