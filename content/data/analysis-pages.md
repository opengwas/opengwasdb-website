---
title: How to read an analysis page
lede: What the plots, checks and numbers on each analysis page mean.
description: What the plots, checks, corrections and numbers on OpenGWAS analysis pages mean, and what they can't tell you.
---

Everything on an analysis page comes from the records of its store release. Nothing is written by hand for one analysis.

## Association plot

The plot at the top shows the strongest association in each part of the genome, from chromosome 1 to X. Observed and imputed variants both count.

- The dashed line is p = 5×10⁻⁸. Heights are compressed for p below 10⁻¹⁰.
- A dot marks a part of the genome with at least one clumped hit. When most parts have one, none are marked.
- A gap means that nothing there reached p = 5×10⁻⁴, or that there is no data there.

## Ancestry breakdown

We estimate the breakdown from the study's allele frequencies. It gives shares of ancestry, not of participants: a study of people with mixed ancestry and a study that combines two groups can look the same. Small shares can be error in the estimate.

## Layout

- **Dense:** every analysis in the store shares one list of variants, with a value or a gap for each.
- **Ragged:** each analysis keeps its own list of variants, so the lists can differ.
- **Hybrid:** analyses share one list, as in a dense store. Variants a study has beyond that list are kept separately, and are never imputed.

## Imputation quality

Imputed variants were not in the study's results. We estimate them from nearby variants and a reference panel, a method called summary statistics imputation.

Each imputed variant has a predicted r², called `r2_pred`. It predicts how closely the imputed value follows the one the study would have measured, from 0 to 1. The plot shows it by minor allele frequency in the reference panel:

- the dot is the mean
- the box holds the middle half of the variants
- the line runs from the 5th to the 95th percentile.

Rare variants are usually predicted less well. The plot leaves out frequencies with fewer than 100 imputed variants.

`r2_pred` is a prediction. We have not tested it for each analysis against values that were measured. You can filter on it, as you would on an imputation INFO score.

## Checks

A check that could not be made says so. Passing a check does not show that an analysis has no faults.

**Allele frequencies** compares the study's frequencies with a reference. A pass means they show no sign of being for the wrong allele. It does not show that the effects point the right way.

**Effects and p-values** takes a sample of variants and works out p-values from the effects and standard errors. A pass means they are typically close to the study's own p-values. It cannot show a wrong direction, or a wrong scale that the effects and standard errors share.

## Corrections and conversions

These are the faults we found and corrected, in the study's own file or in an earlier release of ours. "None recorded" means that we have made no correction, not that we looked for every fault.

Positions are all on GRCh38. The page says where we converted them from GRCh37.

## Effects

Most effects are per standard deviation of the trait, or log odds ratios or log hazard ratios. The page gives the scale the source used, and what we did to change it.
