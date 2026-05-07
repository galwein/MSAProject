#!/usr/bin/env Rscript
# Graph 2: Head-to-head scatter - Baseline vs Custom CDR3 RMSD
# Analogous to NanoNet Figure 2D/E - each dot = one PDB

library(ggplot2)
library(dplyr)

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
  annotate("text", x = max_val * 0.95, y = max_val * 0.08,
           label = paste0("Improved: ", improved, "/", total, "\nWorsened: ", worsened, "/", total),
           hjust = 1, size = 4, fontface = "italic") +
  labs(
    title = "CDR3 Ca RMSD: Baseline vs Custom MSA",
    subtitle = "Points below diagonal = Custom MSA improved prediction",
    x = "Baseline CDR3 Ca RMSD (Å)",
    y = "Custom MSA CDR3 Ca RMSD (Å)"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 16)
  )

ggsave("02_scatter_baseline_vs_custom_cdr3.pdf", p, width = 7, height = 7)
ggsave("02_scatter_baseline_vs_custom_cdr3.png", p, width = 7, height = 7, dpi = 300)
cat("Saved 02_scatter_baseline_vs_custom_cdr3.pdf/png\n")
