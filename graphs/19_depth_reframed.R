#!/usr/bin/env Rscript
# Reframed MSA-depth vs. CDR3 improvement plots for slide 19.
#
# Replaces the original 04b plot (which used Pearson r) with two views that
# expose the heteroscedastic pattern the audience asked about:
#   (a) Funnel:  |ΔCα RMSD| vs MSA depth, log-x, with a "risk zone" shaded
#   (b) Binned:  ΔCα RMSD by depth bucket (Shallow / Moderate / Deep)
#
# Inputs:
#   data/rmsd_comparison_all_conditions.csv  (per-target RMSDs)
#   data/msa_depth_from_af3_input.csv        (per-target MSA depth: count of sequences
#                                              in AF3's `unpairedMsa` input minus the
#                                              query, extracted from
#                                              inference_custom_msa_v2/{id}/{id}_data.json
#                                              on cinder. This is the MSA AF3 actually
#                                              saw, so it pairs correctly with the
#                                              custom_* RMSD columns.)
#
# Note on N: the shared baseline+custom set is 20 targets and all 20 now have
# matching MSA-depth values (a previous depth file based on the legacy
# msa_exhaustive_old/ pipeline was missing 7q6c_0 and used inconsistent depths).

suppressPackageStartupMessages({
  library(ggplot2)
  library(dplyr)
  library(scales)
})
options(bitmapType = "cairo")

# ── Load & prepare ──────────────────────────────────────────────────
rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_from_af3_input.csv")

df <- rmsd %>%
  inner_join(msa, by = "pdb_id") %>%
  filter(!is.na(baseline_cdr3_ca_rmsd), !is.na(custom_cdr3_ca_rmsd)) %>%
  mutate(
    delta     = custom_cdr3_ca_rmsd - baseline_cdr3_ca_rmsd,
    abs_delta = abs(delta),
    improved  = delta < 0
  )

cat(sprintf("N = %d targets; depth range %d–%d\n",
            nrow(df), min(df$estimated_msa_depth), max(df$estimated_msa_depth)))

# ── Shared style ────────────────────────────────────────────────────
GREEN <- "#59A14F"
RED   <- "#E15759"
MUTED <- "#777777"
NAVY  <- "#1F4E79"
RISK_FILL <- "#F5C6CB"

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
    panel.grid.minor = element_blank()
  )

# ── (a) Funnel: |ΔRMSD| vs depth, log-x, risk zone ──────────────────
RISK_THRESHOLD <- 100

n_risk_fail  <- sum(df$abs_delta > 1 & !df$improved & df$estimated_msa_depth < RISK_THRESHOLD)
n_total_fail <- sum(df$abs_delta > 1 & !df$improved)

pA <- ggplot(df, aes(x = estimated_msa_depth, y = abs_delta)) +
  annotate("rect",
           xmin = 0.8, xmax = RISK_THRESHOLD,
           ymin = -Inf, ymax = Inf,
           fill = RISK_FILL, alpha = 0.30) +
  annotate("text",
           x = sqrt(0.8 * RISK_THRESHOLD),
           y = max(df$abs_delta) * 0.95,
           label = sprintf("Risk zone\n(depth < %d)", RISK_THRESHOLD),
           color = "#A93226", fontface = "bold", size = 11, hjust = 0.5, vjust = 1) +
  geom_point(aes(color = improved), size = 8, alpha = 0.85,
             stroke = 0.8, shape = 21, fill = NA) +
  geom_point(aes(fill = improved), size = 8, alpha = 0.85,
             stroke = 0.8, shape = 21, color = "white") +
  scale_x_log10(labels = label_number(accuracy = 1)) +
  scale_color_manual(values = c("TRUE" = GREEN, "FALSE" = RED),
                     labels = c("TRUE" = "Improved", "FALSE" = "Worsened")) +
  scale_fill_manual(values  = c("TRUE" = GREEN, "FALSE" = RED),
                    labels  = c("TRUE" = "Improved", "FALSE" = "Worsened")) +
  annotate("text",
           x = Inf, y = Inf,
           label = sprintf("%d of %d failures (>1 Å) sit in the risk zone",
                           n_risk_fail, n_total_fail),
           hjust = 1.05, vjust = 1.6, color = MUTED, size = 9) +
  labs(
    title = "Large prediction errors cluster at low MSA depth",
    x = "MSA depth (sequences, log scale)",
    y = "|ΔCα RMSD| vs. baseline (Å)",
    caption = sprintf("N = %d targets", nrow(df))
  ) +
  base_theme

ggsave("19a_abs_delta_vs_depth_funnel.pdf", pA, width = 11, height = 7, device = cairo_pdf)
ggsave("19a_abs_delta_vs_depth_funnel.png", pA, width = 11, height = 7, dpi = 300, type = "cairo")

# ── (b) Binned strip plot by depth bucket ───────────────────────────
df_bin <- df %>%
  mutate(depth_bin = cut(estimated_msa_depth,
                         breaks = c(0, 50, 200, Inf),
                         labels = c("Shallow\n(<50)",
                                    "Moderate\n(50–200)",
                                    "Deep\n(>200)"),
                         right  = FALSE))

bin_stats <- df_bin %>%
  group_by(depth_bin) %>%
  summarise(
    n     = n(),
    worst = max(delta),
    .groups = "drop"
  )

annot_y <- max(df_bin$delta) + 1.4

pB <- ggplot(df_bin, aes(x = depth_bin, y = delta)) +
  geom_hline(yintercept = 0, linetype = "dashed", color = MUTED, linewidth = 0.8) +
  geom_boxplot(width = 0.55, outlier.shape = NA,
               fill = "#EAEAEA", color = MUTED, linewidth = 0.9) +
  geom_jitter(aes(fill = improved), width = 0.16, size = 9, alpha = 0.85,
              shape = 21, color = "white", stroke = 1) +
  geom_text(data = bin_stats,
            aes(x = depth_bin, y = annot_y,
                label = sprintf("n = %d\nworst = %+.1f Å", n, worst)),
            inherit.aes = FALSE,
            color = MUTED, size = 8.5, lineheight = 1) +
  scale_fill_manual(values = c("TRUE" = GREEN, "FALSE" = RED),
                    labels = c("TRUE" = "Improved", "FALSE" = "Worsened")) +
  labs(
    title = NULL,
    x = NULL,
    y = "ΔCα RMSD, Custom − Baseline (Å)",
    caption = "Boxes: IQR per bin   ·   dashed line: no change vs. baseline"
  ) +
  coord_cartesian(ylim = c(min(df_bin$delta) - 0.6, annot_y + 1.0)) +
  base_theme

ggsave("19b_delta_by_depth_bins.pdf", pB, width = 11, height = 7, device = cairo_pdf)
ggsave("19b_delta_by_depth_bins.png", pB, width = 11, height = 7, dpi = 300, type = "cairo")

cat("Saved 19a and 19b (PDF + PNG)\n")
