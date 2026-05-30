#!/usr/bin/env Rscript
# Graph 2: Head-to-head scatter - Baseline vs Custom CDR3 RMSD
# Analogous to NanoNet Figure 2D/E - each dot = one PDB

library(ggplot2)
library(dplyr)
options(bitmapType = "cairo")

df <- read.csv("data/rmsd_comparison_all_conditions.csv")

shared <- df %>%
  filter(!is.na(baseline_cdr3_ca_rmsd) & !is.na(custom_cdr3_ca_rmsd))

max_val <- max(c(shared$baseline_cdr3_ca_rmsd, shared$custom_cdr3_ca_rmsd), na.rm = TRUE) * 1.05

improved <- sum(shared$custom_cdr3_ca_rmsd < shared$baseline_cdr3_ca_rmsd)
worsened <- sum(shared$custom_cdr3_ca_rmsd > shared$baseline_cdr3_ca_rmsd)
total    <- nrow(shared)

p <- ggplot(shared, aes(x = baseline_cdr3_ca_rmsd, y = custom_cdr3_ca_rmsd)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", color = "grey50", linewidth = 0.7) +
  geom_point(aes(color = custom_cdr3_ca_rmsd < baseline_cdr3_ca_rmsd),
             size = 3, alpha = 0.85) +
  scale_color_manual(
    values = c("TRUE" = "#59A14F", "FALSE" = "#E15759"),
    labels = c("TRUE" = "Improved", "FALSE" = "Worsened"),
    name = NULL
  ) +
  coord_equal(xlim = c(0, max_val), ylim = c(0, max_val)) +
  labs(
    title = "CDR3 RMSD: baseline vs custom",
    subtitle = "Below diagonal = custom improved",
    x = "Baseline CDR3 Cα RMSD (Å)",
    y = "Custom-MSA CDR3 Cα RMSD (Å)"
  ) +
  theme_minimal(base_size = 22) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 20)
  )

ggsave("02_scatter_baseline_vs_custom_cdr3.pdf", p, width = 7, height = 7)
ggsave("02_scatter_baseline_vs_custom_cdr3.png", p, width = 7, height = 7, dpi = 300)
cat("Saved 02_scatter_baseline_vs_custom_cdr3.pdf/png\n")
