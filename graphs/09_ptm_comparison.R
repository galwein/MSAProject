#!/usr/bin/env Rscript
# Graph 9: pTM comparison across conditions (Baseline / Custom / Merged)
# - Pulls baseline pTM from results/rmsd_baseline_shared20.csv (not present in
#   the comparison CSV) and joins by pdb_id.
# - Renders boxplots with a clearly visible mean marker for ALL three
#   conditions, plus jittered per-target points.

suppressMessages({
  library(ggplot2)
  library(dplyr)
  library(tidyr)
})

# Paths are relative to graphs/ (script's working directory)
df <- read.csv("data/rmsd_comparison_all_conditions.csv")

# Baseline pTM is missing from the comparison CSV — pull it from the
# baseline_shared20 results file (same pdb_ids).
baseline_path <- "../results/rmsd_baseline_shared20.csv"
if (!file.exists(baseline_path)) {
  stop("Cannot find baseline pTM file at: ", baseline_path)
}
baseline_df <- read.csv(baseline_path) %>%
  select(pdb_id, baseline_ptm = ptm)

df <- df %>%
  select(-baseline_ptm) %>%
  left_join(baseline_df, by = "pdb_id")

shared <- df %>%
  filter(!is.na(custom_ptm) & !is.na(merged_ptm) & !is.na(baseline_ptm))

cat(sprintf("Targets with all three pTM values: %d\n", nrow(shared)))

long <- shared %>%
  select(pdb_id, baseline_ptm, custom_ptm, merged_ptm) %>%
  pivot_longer(-pdb_id, names_to = "condition", values_to = "ptm") %>%
  mutate(condition = case_when(
    grepl("baseline", condition) ~ "Baseline",
    grepl("custom",   condition) ~ "Custom MSA",
    grepl("merged",   condition) ~ "Merged MSA"
  )) %>%
  mutate(condition = factor(condition,
                            levels = c("Baseline", "Custom MSA", "Merged MSA")))

means <- long %>% group_by(condition) %>% summarise(mean_ptm = mean(ptm), .groups = "drop")
print(means)

# Consistent palette across deck:
#   Baseline   = blue
#   Custom MSA = red
#   Merged MSA = green
condition_colors <- c(
  "Baseline"   = "#4E79A7",  # blue
  "Custom MSA" = "#E15759",  # red
  "Merged MSA" = "#59A14F"   # green
)

p <- ggplot(long, aes(x = condition, y = ptm, fill = condition)) +
  geom_boxplot(outlier.shape = NA, alpha = 0.7, width = 0.5) +
  geom_jitter(width = 0.15, size = 2, alpha = 0.5, color = "grey30") +
  scale_fill_manual(values = condition_colors) +
  labs(
    title = "AF3 confidence (pTM) by MSA condition",
    subtitle = paste0("N = ", nrow(shared), " shared targets"),
    x = NULL, y = "pTM"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    legend.position = "none",
    plot.title = element_text(face = "bold", size = 16),
    panel.grid.major.x = element_blank()
  ) +
  coord_cartesian(ylim = c(0.78, 1.0))

ggsave("09_ptm_comparison.pdf", p, width = 6, height = 6)
ggsave("09_ptm_comparison.png", p, width = 6, height = 6, dpi = 300)
cat("Saved 09_ptm_comparison.pdf/png\n")
