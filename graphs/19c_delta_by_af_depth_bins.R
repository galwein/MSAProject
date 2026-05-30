#!/usr/bin/env Rscript
# Variant of 19b styled identically, but using the AlphaFold paper's MSA-depth
# thresholds for the bin boundaries:
#   Danger floor:  depth < 30   ("accuracy decreases substantially")
#   Rising:        30 <= depth < 100
#   Plateau:       depth >= 100 ("gains become small")
# Source: Jumper et al. 2021 (Nature), Fig 5a + MSA-depth section.

suppressPackageStartupMessages({
  library(ggplot2)
  library(dplyr)
  library(scales)
})
options(bitmapType = "cairo")

rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_from_af3_input.csv")

df <- rmsd %>%
  inner_join(msa, by = "pdb_id") %>%
  filter(!is.na(baseline_cdr3_ca_rmsd), !is.na(custom_cdr3_ca_rmsd)) %>%
  mutate(
    delta    = custom_cdr3_ca_rmsd - baseline_cdr3_ca_rmsd,
    improved = delta < 0
  )

cat(sprintf("N = %d targets; depth range %d-%d\n",
            nrow(df), min(df$estimated_msa_depth), max(df$estimated_msa_depth)))

GREEN <- "#59A14F"
RED   <- "#E15759"
MUTED <- "#777777"
NAVY  <- "#1F4E79"

base_theme <- theme_minimal(base_size = 36) +
  theme(
    plot.title       = element_text(face = "bold", size = 40, color = NAVY,
                                    margin = margin(b = 12)),
    plot.caption     = element_text(size = 22, color = MUTED, hjust = 0,
                                    margin = margin(t = 10)),
    axis.title       = element_text(size = 32, color = "#2D2D2D"),
    axis.title.x     = element_text(margin = margin(t = 10)),
    axis.title.y     = element_text(margin = margin(r = 10)),
    axis.text        = element_text(size = 28, color = "#2D2D2D"),
    legend.position  = "top",
    legend.title     = element_blank(),
    legend.text      = element_text(size = 28),
    legend.key.size  = unit(1.2, "cm"),
    panel.grid.minor = element_blank(),
    plot.margin      = margin(t = 18, r = 14, b = 8, l = 8)
  )

df_bin <- df %>%
  mutate(depth_bin = cut(estimated_msa_depth,
                         breaks = c(0, 30, 100, Inf),
                         labels = c("Danger\n< 30",
                                    "Rising\n30 - 100",
                                    "Plateau\n>= 100"),
                         right  = FALSE))

bin_stats <- df_bin %>%
  group_by(depth_bin) %>%
  summarise(
    n     = n(),
    best  = min(delta),
    worst = max(delta),
    .groups = "drop"
  )

annot_y <- max(df_bin$delta) + 2.6

pB <- ggplot(df_bin, aes(x = depth_bin, y = delta)) +
  geom_hline(yintercept = 0, linetype = "dashed", color = MUTED, linewidth = 0.8) +
  geom_boxplot(width = 0.55, outlier.shape = NA,
               fill = "#EAEAEA", color = MUTED, linewidth = 0.9) +
  geom_jitter(aes(fill = improved), width = 0.16, size = 9, alpha = 0.85,
              shape = 21, color = "white", stroke = 1) +
  geom_text(data = bin_stats,
            aes(x = depth_bin, y = annot_y,
                label = sprintf("n = %d\nbest    %+.1f Å\nworst  %+.1f Å",
                                n, best, worst)),
            inherit.aes = FALSE,
            color = MUTED, size = 9.5, lineheight = 1.05) +
  scale_fill_manual(values = c("TRUE" = GREEN, "FALSE" = RED),
                    labels = c("TRUE" = "Improved", "FALSE" = "Worsened")) +
  labs(
    title = NULL,
    x = "MSA depth bin (sequences)",
    y = "ΔCα RMSD, Custom − Baseline (Å)",
    caption = "Boxes: IQR per bin"
  ) +
  coord_cartesian(ylim = c(min(df_bin$delta) - 0.6, annot_y + 2.5), clip = "off") +
  base_theme

ggsave("19c_delta_by_af_depth_bins.pdf", pB, width = 11, height = 7, device = cairo_pdf)
ggsave("19c_delta_by_af_depth_bins.png", pB, width = 11, height = 7, dpi = 300, type = "cairo")
cat("Saved 19c (PDF + PNG)\n")
