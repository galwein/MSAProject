#!/usr/bin/env Rscript
# Graph 1: Boxplot of Framework + CDR1/2/3 RMSD across 3 conditions
# Analogous to NanoNet Figure 2A - the "main results" figure

library(ggplot2)
library(dplyr)
library(tidyr)

df <- read.csv("data/rmsd_comparison_all_conditions.csv")

# Reshape: each row = (pdb_id, region, condition, rmsd)
long <- df %>%
  select(pdb_id,
         baseline_fit_rmsd, custom_fit_rmsd, merged_fit_rmsd,
         baseline_cdr1_ca_rmsd, custom_cdr1_ca_rmsd, merged_cdr1_ca_rmsd,
         baseline_cdr2_ca_rmsd, custom_cdr2_ca_rmsd, merged_cdr2_ca_rmsd,
         baseline_cdr3_ca_rmsd, custom_cdr3_ca_rmsd, merged_cdr3_ca_rmsd) %>%
  pivot_longer(-pdb_id, names_to = "metric", values_to = "rmsd") %>%
  filter(!is.na(rmsd)) %>%
  mutate(
    condition = case_when(
      grepl("^baseline_", metric) ~ "Baseline",
      grepl("^custom_",   metric) ~ "Custom MSA",
      grepl("^merged_",   metric) ~ "Merged MSA"
    ),
    region = case_when(
      grepl("fit_rmsd",      metric) ~ "Framework",
      grepl("cdr1_ca_rmsd",  metric) ~ "CDR1",
      grepl("cdr2_ca_rmsd",  metric) ~ "CDR2",
      grepl("cdr3_ca_rmsd",  metric) ~ "CDR3"
    )
  )

long$region    <- factor(long$region, levels = c("Framework", "CDR1", "CDR2", "CDR3"))
long$condition <- factor(long$condition, levels = c("Baseline", "Custom MSA", "Merged MSA"))

condition_colors <- c("Baseline" = "#4E79A7", "Custom MSA" = "#E15759", "Merged MSA" = "#59A14F")

p <- ggplot(long, aes(x = region, y = rmsd, fill = condition)) +
  geom_boxplot(outlier.size = 1.2, alpha = 0.85, position = position_dodge(0.75), width = 0.65) +
  scale_fill_manual(values = condition_colors) +
  labs(
    title = "Structural Accuracy by Region and MSA Condition",
    subtitle = "Ca RMSD (Å) - lower is better",
    x = NULL, y = "Ca RMSD (Å)", fill = "Condition"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 16),
    panel.grid.major.x = element_blank()
  )

ggsave("01_boxplot_cdr_regions_by_condition.pdf", p, width = 9, height = 6)
ggsave("01_boxplot_cdr_regions_by_condition.png", p, width = 9, height = 6, dpi = 300)
cat("Saved 01_boxplot_cdr_regions_by_condition.pdf/png\n")
