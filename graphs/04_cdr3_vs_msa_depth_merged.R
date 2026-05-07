#!/usr/bin/env Rscript
# Graph 4 (merged variant): CDR3 RMSD improvement from Merged MSA vs MSA depth
# Same shape as 04b but for the merged condition (default + custom),
# which is the recommended pipeline.
#
# X axis: depth of the *custom* hits we added on top of the default MSA
#         (this is the only thing that varies across our targets).
# Y axis: Delta RMSD = merged - baseline   (negative = merged improved CDR3).

suppressMessages({
  library(ggplot2)
  library(dplyr)
})

rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_estimated.csv")

merged <- rmsd %>%
  inner_join(msa, by = "pdb_id") %>%
  filter(!is.na(baseline_cdr3_ca_rmsd) & !is.na(merged_cdr3_ca_rmsd)) %>%
  mutate(delta_cdr3 = merged_cdr3_ca_rmsd - baseline_cdr3_ca_rmsd)

cat(sprintf("Targets with merged + baseline CDR3 RMSD + depth: %d\n", nrow(merged)))

cor_val <- cor(merged$estimated_msa_depth, merged$delta_cdr3, use = "complete.obs")

p <- ggplot(merged, aes(x = estimated_msa_depth, y = delta_cdr3)) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "grey50") +
  geom_point(aes(color = delta_cdr3 < 0), size = 3, alpha = 0.75) +
  geom_smooth(method = "lm", se = TRUE, color = "grey30", alpha = 0.15, linewidth = 0.8) +
  scale_color_manual(
    values = c("TRUE" = "#59A14F", "FALSE" = "#E15759"),
    labels = c("TRUE" = "Improved", "FALSE" = "Worsened"),
    name = NULL
  ) +
  annotate(
    "text",
    x = max(merged$estimated_msa_depth) * 0.8,
    y = max(merged$delta_cdr3) * 0.9,
    label = paste0("r = ", round(cor_val, 2)),
    size = 4.5, fontface = "italic"
  ) +
  labs(
    title    = "CDR3 Improvement vs MSA Depth (Merged)",
    subtitle = "Negative = Merged MSA improved over Baseline",
    x = "Estimated Custom-MSA Depth (sequences)",
    y = "Delta-RMSD (Å) - Merged minus Baseline"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 16)
  )

ggsave("04b_delta_rmsd_vs_msa_depth_merged.pdf", p, width = 8, height = 6)
ggsave("04b_delta_rmsd_vs_msa_depth_merged.png", p, width = 8, height = 6, dpi = 300)
cat("Saved 04b_delta_rmsd_vs_msa_depth_merged.pdf/png\n")
