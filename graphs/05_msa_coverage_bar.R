#!/usr/bin/env Rscript
# Graph 5: MSA coverage bar - how many targets got custom MSA hits
# Shows the "sparse MSA" challenge

library(ggplot2)
library(dplyr)

rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_estimated.csv")

# Total targets in baseline
total_targets <- sum(!is.na(rmsd$baseline_cdr3_ca_rmsd) | !is.na(rmsd$custom_cdr3_ca_rmsd) | !is.na(rmsd$merged_cdr3_ca_rmsd))

# Targets with custom MSA (non-NA custom column in comparison)
has_custom  <- sum(!is.na(rmsd$custom_cdr3_ca_rmsd))
no_custom   <- total_targets - has_custom
has_merged  <- sum(!is.na(rmsd$merged_cdr3_ca_rmsd))

coverage <- data.frame(
  category = c("Has Custom MSA", "Baseline Only"),
  count = c(has_custom, no_custom)
) %>%
  mutate(
    category = factor(category, levels = c("Has Custom MSA", "Baseline Only")),
    pct = round(100 * count / total_targets, 1)
  )

p <- ggplot(coverage, aes(x = category, y = count, fill = category)) +
  geom_col(alpha = 0.85, width = 0.6) +
  geom_text(aes(label = paste0(count, " (", pct, "%)")), vjust = -0.5, size = 5, fontface = "bold") +
  scale_fill_manual(values = c("Has Custom MSA" = "#59A14F", "Baseline Only" = "#BAB0AC")) +
  scale_y_continuous(expand = expansion(mult = c(0, 0.15))) +
  labs(
    title = "MSA Coverage Across Benchmark Targets",
    subtitle = paste0("N = ", total_targets, " nanobodies from benchAbsGray"),
    x = NULL, y = "Number of Targets"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "none",
    plot.title = element_text(face = "bold", size = 16),
    panel.grid.major.x = element_blank()
  )

ggsave("05_msa_coverage_bar.pdf", p, width = 6, height = 5)
ggsave("05_msa_coverage_bar.png", p, width = 6, height = 5, dpi = 300)
cat("Saved 05_msa_coverage_bar.pdf/png\n")
