#!/usr/bin/env Rscript
# Graph 4: CDR3 RMSD vs estimated MSA depth
# Your unique figure - tests the core hypothesis

library(ggplot2)
library(dplyr)
options(bitmapType = "cairo")

rmsd <- read.csv("data/rmsd_comparison_all_conditions.csv")
msa  <- read.csv("data/msa_depth_estimated.csv")

merged <- rmsd %>%
  inner_join(msa, by = "pdb_id") %>%
  filter(!is.na(baseline_cdr3_ca_rmsd))

# Reshape to have baseline + custom in same plot
plot_data <- merged %>%
  select(pdb_id, estimated_msa_depth,
         baseline_cdr3_ca_rmsd, custom_cdr3_ca_rmsd) %>%
  filter(!is.na(custom_cdr3_ca_rmsd)) %>%
  tidyr::pivot_longer(
    cols = c(baseline_cdr3_ca_rmsd, custom_cdr3_ca_rmsd),
    names_to = "condition", values_to = "cdr3_rmsd"
  ) %>%
  mutate(condition = ifelse(grepl("baseline", condition), "Baseline", "Custom MSA"))

# Also compute delta
delta_data <- merged %>%
  filter(!is.na(custom_cdr3_ca_rmsd)) %>%
  mutate(delta_cdr3 = custom_cdr3_ca_rmsd - baseline_cdr3_ca_rmsd)

# Plot A: CDR3 RMSD by condition vs MSA depth
p1 <- ggplot(plot_data, aes(x = estimated_msa_depth, y = cdr3_rmsd, color = condition)) +
  geom_point(size = 3, alpha = 0.7) +
  geom_smooth(method = "lm", se = TRUE, alpha = 0.15, linewidth = 0.8) +
  scale_x_log10() +
  scale_color_manual(values = c("Baseline" = "#4E79A7", "Custom MSA" = "#E15759"), name = NULL) +
  labs(
    title = "CDR3 Accuracy vs MSA Depth",
    subtitle = "Does deeper custom MSA improve CDR3 prediction?",
    x = "Estimated MSA Depth (log scale)",
    y = "CDR3 Ca RMSD (Å)"
  ) +
  theme_minimal(base_size = 18) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 22)
  )

# Plot B: Delta RMSD vs MSA depth
cor_val <- cor(delta_data$estimated_msa_depth, delta_data$delta_cdr3, use = "complete.obs")

p2 <- ggplot(delta_data, aes(x = estimated_msa_depth, y = delta_cdr3)) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "grey50") +
  geom_point(aes(color = delta_cdr3 < 0), size = 3, alpha = 0.7) +
  geom_smooth(method = "lm", se = TRUE, color = "grey30", alpha = 0.15, linewidth = 0.8) +
  scale_color_manual(values = c("TRUE" = "#59A14F", "FALSE" = "#E15759"),
                     labels = c("TRUE" = "Improved", "FALSE" = "Worsened"),
                     name = NULL) +
  annotate("text", x = max(delta_data$estimated_msa_depth) * 0.8, y = max(delta_data$delta_cdr3) * 0.9,
           label = paste0("r = ", round(cor_val, 2)), size = 6.5, fontface = "italic") +
  labs(
    title = "CDR3 Improvement vs MSA Depth",
    subtitle = "Negative = Custom MSA improved over Baseline",
    x = "MSA depth (sequences)",
    y = "ΔCα RMSD, Custom − Baseline (Å)"
  ) +
  theme_minimal(base_size = 18) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 22)
  )

ggsave("04a_cdr3_rmsd_vs_msa_depth.pdf", p1, width = 8, height = 6)
ggsave("04a_cdr3_rmsd_vs_msa_depth.png", p1, width = 8, height = 6, dpi = 300)
ggsave("04b_delta_rmsd_vs_msa_depth.pdf", p2, width = 8, height = 6)
ggsave("04b_delta_rmsd_vs_msa_depth.png", p2, width = 8, height = 6, dpi = 300)
cat("Saved 04a and 04b\n")
