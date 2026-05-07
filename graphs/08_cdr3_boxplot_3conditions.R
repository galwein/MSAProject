#!/usr/bin/env Rscript
# Graph 8: CDR3-only boxplot - 3 conditions side by side (hero figure)
# Focused on the most variable region - the main result

library(ggplot2)
library(dplyr)
library(tidyr)

df <- read.csv("data/rmsd_comparison_all_conditions.csv")

# Only shared subset for fair comparison
shared <- df %>%
  filter(!is.na(baseline_cdr3_ca_rmsd) & !is.na(custom_cdr3_ca_rmsd) & !is.na(merged_cdr3_ca_rmsd))

long <- shared %>%
  select(pdb_id, baseline_cdr3_ca_rmsd, custom_cdr3_ca_rmsd, merged_cdr3_ca_rmsd) %>%
  pivot_longer(-pdb_id, names_to = "condition", values_to = "cdr3_rmsd") %>%
  mutate(condition = case_when(
    grepl("baseline", condition) ~ "Baseline",
    grepl("custom",   condition) ~ "Custom MSA",
    grepl("merged",   condition) ~ "Merged MSA"
  )) %>%
  mutate(condition = factor(condition, levels = c("Baseline", "Custom MSA", "Merged MSA")))

condition_colors <- c("Baseline" = "#4E79A7", "Custom MSA" = "#E15759", "Merged MSA" = "#59A14F")

p <- ggplot(long, aes(x = condition, y = cdr3_rmsd, fill = condition)) +
  geom_boxplot(outlier.shape = NA, alpha = 0.7, width = 0.5) +
  geom_jitter(width = 0.15, size = 2, alpha = 0.5, color = "grey30") +
  scale_fill_manual(values = condition_colors) +
  labs(
    title = "CDR3 Loop Prediction Accuracy",
    subtitle = paste0("N = ", nrow(shared), " shared targets (Ca RMSD)"),
    x = NULL, y = "CDR3 Ca RMSD (Å)"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "none",
    plot.title = element_text(face = "bold", size = 16),
    panel.grid.major.x = element_blank()
  )

ggsave("08_cdr3_boxplot_3conditions.pdf", p, width = 6, height = 6)
ggsave("08_cdr3_boxplot_3conditions.png", p, width = 6, height = 6, dpi = 300)
cat("Saved 08_cdr3_boxplot_3conditions.pdf/png\n")
