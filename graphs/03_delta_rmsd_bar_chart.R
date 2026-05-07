#!/usr/bin/env Rscript
# Graph 3: Delta RMSD bar chart (Custom - Baseline) per target, sorted
# Green = improved, Red = worsened

library(ggplot2)
library(dplyr)

df <- read.csv("data/rmsd_comparison_all_conditions.csv")

delta <- df %>%
  filter(!is.na(baseline_cdr3_ca_rmsd) & !is.na(custom_cdr3_ca_rmsd)) %>%
  mutate(delta_cdr3 = custom_cdr3_ca_rmsd - baseline_cdr3_ca_rmsd) %>%
  arrange(delta_cdr3) %>%
  mutate(
    pdb_id = factor(pdb_id, levels = pdb_id),
    direction = ifelse(delta_cdr3 < 0, "Improved", "Worsened")
  )

improved <- sum(delta$delta_cdr3 < 0)
worsened <- sum(delta$delta_cdr3 > 0)

p <- ggplot(delta, aes(x = pdb_id, y = delta_cdr3, fill = direction)) +
  geom_col(alpha = 0.85) +
  geom_hline(yintercept = 0, linewidth = 0.5) +
  scale_fill_manual(values = c("Improved" = "#59A14F", "Worsened" = "#E15759"), name = NULL) +
  labs(
    title = "Per-Target CDR3 RMSD Change: Custom MSA vs Baseline",
    subtitle = paste0("Improved: ", improved, " | Worsened: ", worsened,
                      " | Mean Delta-: ", round(mean(delta$delta_cdr3), 2), " Å"),
    x = NULL, y = "Delta-RMSD (Å) - Custom minus Baseline"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    axis.text.x = element_text(angle = 90, hjust = 1, vjust = 0.5, size = 7),
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 15),
    panel.grid.major.x = element_blank()
  )

ggsave("03_delta_rmsd_bar_chart.pdf", p, width = 12, height = 6)
ggsave("03_delta_rmsd_bar_chart.png", p, width = 12, height = 6, dpi = 300)
cat("Saved 03_delta_rmsd_bar_chart.pdf/png\n")
