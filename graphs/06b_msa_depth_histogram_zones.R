#!/usr/bin/env Rscript
# Graph 6b (draft): MSA depth histogram with AF paper threshold zones
# - red zone: <30 sequences (AF paper: accuracy decreases substantially)
# - amber zone: 30-100 (rising)
# - green zone: >=100 (gains become small)

library(ggplot2)
library(dplyr)
options(bitmapType = "cairo")

rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_from_af3_input.csv")
# Restrict to the predicted comparison set: targets that have both
# baseline and custom CDR3 Ca RMSD values (these are the N shown on slide 17).
msa_with_hits <- merge(rmsd, msa, by = "pdb_id") %>%
  filter(!is.na(baseline_cdr3_ca_rmsd),
         !is.na(custom_cdr3_ca_rmsd))

med <- median(msa_with_hits$estimated_msa_depth)
n   <- nrow(msa_with_hits)

# log-spaced bin edges so the long tail is visible
breaks <- c(2, 5, 10, 20, 30, 50, 70, 100, 150, 220, 320, 470, 680, 1000)

p <- ggplot(msa_with_hits, aes(x = estimated_msa_depth)) +
  # background zones
  annotate("rect", xmin = 2,   xmax = 30,   ymin = -Inf, ymax = Inf,
           fill = "#E15759", alpha = 0.10) +
  annotate("rect", xmin = 30,  xmax = 100,  ymin = -Inf, ymax = Inf,
           fill = "#F0A23A", alpha = 0.10) +
  annotate("rect", xmin = 100, xmax = 1200, ymin = -Inf, ymax = Inf,
           fill = "#59A14F", alpha = 0.10) +
  geom_histogram(breaks = breaks, fill = "#4E79A7",
                 color = "white", alpha = 0.9) +
  geom_vline(xintercept = 30,  linetype = "dashed",
             color = "#E15759", linewidth = 0.7) +
  geom_vline(xintercept = 100, linetype = "dashed",
             color = "#59A14F", linewidth = 0.7) +
  geom_vline(xintercept = med, linetype = "dotted",
             color = "#2D2D2D", linewidth = 0.7) +
  annotate("text", x = 30,  y = Inf, vjust = 1.5, hjust = 1.05,
           label = "AF danger floor (<30)",
           color = "#E15759", size = 4.8, fontface = "italic") +
  annotate("text", x = 100, y = Inf, vjust = 1.5, hjust = 1.05,
           label = "AF plateau (>=100)",
           color = "#59A14F", size = 4.8, fontface = "italic") +
  annotate("text", x = med, y = Inf, vjust = 3.0, hjust = -0.05,
           label = paste0("our median = ", round(med)),
           color = "#2D2D2D", size = 4.8, fontface = "italic") +
  scale_x_log10(breaks = c(3, 10, 30, 100, 300, 1000),
                limits = c(2.5, 1200)) +
  labs(
    title = "Most of our custom MSAs sit below the AlphaFold plateau",
    subtitle = paste0("N = ", n, " targets with CDR3 hits  -  ",
                      "zones from AlphaFold paper (Jumper et al. 2021, Fig 5a)"),
    x = "MSA depth (sequences, log scale)",
    y = "Number of targets"
  ) +
  theme_minimal(base_size = 16) +
  theme(
    plot.title    = element_text(face = "bold", size = 19),
    plot.subtitle = element_text(color = "#6B7B8D", size = 12),
    panel.grid.minor = element_blank()
  )

ggsave("06b_msa_depth_histogram_zones.png", p,
       width = 9, height = 5.2, dpi = 300)
cat("Saved 06b_msa_depth_histogram_zones.png\n")
