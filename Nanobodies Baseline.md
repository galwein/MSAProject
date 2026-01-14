# Project Baseline: Nanobody MSA-Based Structural Modeling

---

## 1. Overview

The objective of this baseline is to establish a performance benchmark for **nanobody (VHH) structure prediction** using **AlphaFold3 (AF3)**. We will quantify the accuracy gain achieved by using a domain-specific Multiple Sequence Alignment (MSA) derived from OAS, compared to a "Zero-Knowledge" single-sequence input.

---

## 2. Methodology Summary

The baseline follows the evaluation principles of [NanoNet](https://doi.org/10.3389/fimmu.2022.958584) (Cohen et al., 2022). We use specialized antibody/nanobody resources to ensure the evolutionary information is as relevant as possible.

### Data Roles

| Resource | Role | Description |
|----------|------|-------------|
| **SAbDab-nano** | Ground Truth | Experimental structures used to calculate RMSD |
| **OAS** | Evolutionary Context | Observed Antibody Space. Camelid (VHH) subset (~0.8M sequences) as primary search database for MMseqs2 |

---

## 3. Project Phases

### Phase I: Data Curation & Reference Setup

| Step | Description |
|------|-------------|
| **Source** | Extract nanobody structures from SAbDab-nano |
| **Filter** | Apply resolution cutoff (≤ 2.5Å for high quality) |
| **Sequence Conversion** | Convert PDB/CIF files into FASTA format (acts as "Query" for searches and input for AF3) |
| **Redundancy Check** | Ensure test targets have < 90% sequence identity to AF3/NanoNet training sets |

### Phase II: Targeted MSA Generation (The Baseline Variable)

**Targeted Search:** Run MMseqs2 to query test sequences against the OAS VHH database.

**Why OAS?** Unlike general databases (UniRef100), OAS provides a dense cluster of nanobody-specific sequences, which is crucial for capturing the structural variance of the CDR3 loop.

**Sub-sampling Strategy:**

### Phase III: Structural Inference (AF3)

- **Execution:** Run AF3 for each target across a few tiers

| Tier | Name | Description |
|------|------|-------------|
| **Tier 0** | No DB | Single sequence input (no MSA) |
| **Tier 1** | Shallow (Ours)| Truncate `.a3m` file to top 50–100 sequences |
| **Tier 2** | Full OAS Baseline (Ours) | Use full alignment generated from OAS search |
| **Tier 3** | Tomer's DB | 
| **Tier 4** | Default AF MSA |

- **Leakage Control:** Exclude templates search to ensure the model predicts the fold from the MSA signal alone

### Phase IV: Evaluation

1. **Alignment:** Superimpose predicted models onto experimental structures using the Framework Regions
2. **Metrics:** Calculate CDR3 RMSD and track pLDDT confidence scores
3. **The "MSA Delta":** Compare Tier 0 vs. Tier 2 to establish the improvement baseline

---

## 4. Task List

### Infrastructure & Data

- [ ] **OAS Setup:** Download and format the OAS Camelid VHH subset for MMseqs2
- [ ] **SAbDab-nano:** Download PDBs for the test set (Resolution ≤ 2.5Å)
- [ ] **AF3 Access:** Set up a local AlphaFold3 environment capable of accepting custom `.a3m` files

### Implementation

- [ ] **Conversion:** Script to extract FASTA from SAbDab PDB files
- [ ] **Search Pipeline:** Script to automate mmseqs search against the OAS database
- [ ] **Sub-sampling:** Create a utility to parse and truncate `.a3m` files for Tier 1
- [ ] **JSON Prep:** Automate the creation of AF3 input JSONs incorporating the custom MSAs

### Analysis

- [ ] **Inference:** Batch run AF3 on the test set
- [ ] **RMSD Analysis:** Calculate framework-aligned CDR3 RMSD for all Tiers
- [ ] **Documentation:** Plot the results to define the baseline performance level before starting improvements

---

## 5. Reference Links

| Resource | Link |
|----------|------|
| **NanoNet Paper** | [10.3389/fimmu.2022.958584](https://doi.org/10.3389/fimmu.2022.958584) |
| **SAbDab-nano** | [Oxford Protein Informatics Group](https://opig.stats.ox.ac.uk/webapps/sabdab-sabpred/sabdab/nano/) |
| **OAS** | [Observed Antibody Space Home](http://opig.stats.ox.ac.uk/webapps/oas/) |

---

<p align="center">
  <em>Dina's Lab — MSA Project</em>
</p>
