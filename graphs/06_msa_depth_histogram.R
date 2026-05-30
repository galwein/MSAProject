#!/usr/bin/env Rscript
# Graph 6: MSA depth distribution histogram
# Shows most MSAs are shallow

library(ggplot2)
library(dplyr)
options(bitmapType = "cairo")

msa <- read.csv("data/msa_depth_estimated.csv")

# Only include targets that actually had hits (depth > 2 means more than just the query)
msa_with_hits <- msa %>% filter(estimated_msa_depth > 2)

p <- ggplot(msa_with_hits, aes(x = estimated_msa_depth)) +
  geom_histogram(binwidth = 50, fill = "#4E79A7", color = "white", alpha = 0.85) +
  geom_vline(xintercept = median(msa_with_hits$estimated_msa_depth),
             linetype = "dashed", color = "#E15759", linewidth = 0.8) +
  annotate("text", x = median(msa_with_hits$estimated_msa_depth) + 30,
           y = Inf, vjust = 2, hjust = 0,
           label = paste0("Median = ", round(median(msa_with_hits$estimated_msa_depth))),
           color = "#E15759", size = 6.5, fontface = "italic") +
  labs(
    title = "Distribution of Custom MSA Depth",
    subtitle = paste0("Across ", nrow(msa_with_hits), " targets with CDR3 hits in OAS camel DB"),
    x = "MSA depth (sequences)",
    y = "Count"
  ) +
  theme_minimal(base_size = 18) +
  theme(
    plot.title = element_text(face = "bold", size = 22)
  )

ggsave("06_msa_depth_histogram.pdf", p, width = 8, height = 5)
ggsave("06_msa_depth_histogram.png", p, width = 8, height = 5, dpi = 300)
cat("Saved 06_msa_depth_histogram.pdf/png\n")
