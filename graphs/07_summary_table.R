#!/usr/bin/env Rscript
# Graph 7: Summary statistics table (NanoNet Table 1 equivalent)
# Saves as PDF table

library(dplyr)
library(tidyr)
library(ggplot2)
library(gridExtra)

df <- read.csv("data/rmsd_comparison_all_conditions.csv")

# Compute mean and median for each condition × region
stats <- bind_rows(
  # Baseline
  df %>% summarise(
    Condition = "Baseline",
    `Framework (mean)` = round(mean(baseline_fit_rmsd, na.rm=T), 2),
    `Framework (med)`  = round(median(baseline_fit_rmsd, na.rm=T), 2),
    `CDR1 (mean)`      = round(mean(baseline_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR1 (med)`       = round(median(baseline_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR2 (mean)`      = round(mean(baseline_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR2 (med)`       = round(median(baseline_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR3 (mean)`      = round(mean(baseline_cdr3_ca_rmsd, na.rm=T), 2),
    `CDR3 (med)`       = round(median(baseline_cdr3_ca_rmsd, na.rm=T), 2),
    N                  = sum(!is.na(baseline_cdr3_ca_rmsd))
  ),
  df %>% summarise(
    Condition = "Custom MSA",
    `Framework (mean)` = round(mean(custom_fit_rmsd, na.rm=T), 2),
    `Framework (med)`  = round(median(custom_fit_rmsd, na.rm=T), 2),
    `CDR1 (mean)`      = round(mean(custom_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR1 (med)`       = round(median(custom_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR2 (mean)`      = round(mean(custom_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR2 (med)`       = round(median(custom_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR3 (mean)`      = round(mean(custom_cdr3_ca_rmsd, na.rm=T), 2),
    `CDR3 (med)`       = round(median(custom_cdr3_ca_rmsd, na.rm=T), 2),
    N                  = sum(!is.na(custom_cdr3_ca_rmsd))
  ),
  df %>% summarise(
    Condition = "Merged MSA",
    `Framework (mean)` = round(mean(merged_fit_rmsd, na.rm=T), 2),
    `Framework (med)`  = round(median(merged_fit_rmsd, na.rm=T), 2),
    `CDR1 (mean)`      = round(mean(merged_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR1 (med)`       = round(median(merged_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR2 (mean)`      = round(mean(merged_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR2 (med)`       = round(median(merged_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR3 (mean)`      = round(mean(merged_cdr3_ca_rmsd, na.rm=T), 2),
    `CDR3 (med)`       = round(median(merged_cdr3_ca_rmsd, na.rm=T), 2),
    N                  = sum(!is.na(merged_cdr3_ca_rmsd))
  )
)

# Also compute stats for the SHARED subset only (head-to-head comparison)
shared <- df %>% filter(!is.na(baseline_cdr3_ca_rmsd) & !is.na(custom_cdr3_ca_rmsd))
shared_stats <- bind_rows(
  shared %>% summarise(
    Condition = "Baseline (shared)",
    `Framework (mean)` = round(mean(baseline_fit_rmsd, na.rm=T), 2),
    `Framework (med)`  = round(median(baseline_fit_rmsd, na.rm=T), 2),
    `CDR1 (mean)` = round(mean(baseline_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR1 (med)`  = round(median(baseline_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR2 (mean)` = round(mean(baseline_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR2 (med)`  = round(median(baseline_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR3 (mean)` = round(mean(baseline_cdr3_ca_rmsd, na.rm=T), 2),
    `CDR3 (med)`  = round(median(baseline_cdr3_ca_rmsd, na.rm=T), 2),
    N = nrow(shared)
  ),
  shared %>% summarise(
    Condition = "Custom MSA (shared)",
    `Framework (mean)` = round(mean(custom_fit_rmsd, na.rm=T), 2),
    `Framework (med)`  = round(median(custom_fit_rmsd, na.rm=T), 2),
    `CDR1 (mean)` = round(mean(custom_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR1 (med)`  = round(median(custom_cdr1_ca_rmsd, na.rm=T), 2),
    `CDR2 (mean)` = round(mean(custom_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR2 (med)`  = round(median(custom_cdr2_ca_rmsd, na.rm=T), 2),
    `CDR3 (mean)` = round(mean(custom_cdr3_ca_rmsd, na.rm=T), 2),
    `CDR3 (med)`  = round(median(custom_cdr3_ca_rmsd, na.rm=T), 2),
    N = nrow(shared)
  )
)

all_stats <- bind_rows(stats, shared_stats)

# Print to console
cat("\n=== Summary Table (all targets per condition) ===\n")
print(as.data.frame(stats), row.names = FALSE)
cat("\n=== Shared Subset (head-to-head) ===\n")
print(as.data.frame(shared_stats), row.names = FALSE)

# Save as table figure
tt <- gridExtra::tableGrob(all_stats, rows = NULL,
  theme = ttheme_minimal(base_size = 11,
    core    = list(fg_params = list(hjust = 0.5, x = 0.5)),
    colhead = list(fg_params = list(fontface = "bold"))
  ))

pdf("07_summary_table.pdf", width = 14, height = 4)
grid::grid.draw(tt)
dev.off()

# Also save as CSV
write.csv(all_stats, "data/summary_statistics.csv", row.names = FALSE)

cat("Saved 07_summary_table.pdf and data/summary_statistics.csv\n")
