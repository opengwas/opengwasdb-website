---
title: How to read a GWAS page
lede: What the plots, checks and numbers on each GWAS page mean.
description: What the plots, checks, corrections and numbers on GWAS pages mean, and what they can't tell you.
---

A GWAS page is made from our catalogue's records, and the same rules write every page. Some trait labels have been reviewed by hand.

## Association plot

The plot at the top shows the strongest association in each part of the genome, from chromosome 1 to X. Observed and imputed variants both count.

- The dashed line is p = 5×10⁻⁸. Heights are compressed for p below 10⁻¹⁰.
- A dot marks a part of the genome with at least one clumped hit. When most parts have one, none are marked.
- A gap means that nothing there reached p = 5×10⁻⁴, or that there is no data there. A store that keeps only the regions with signals has gaps where a region was not kept.

## Colocalisation

Colocalisation looks for traits and genes whose signals appear to come from the same variants. Where the [Genotype-Phenotype Map](https://gpmap.opengwas.io/) has a page for the same study or gene, we link to it. The map was made separately, so its data, sample sizes and results can differ from ours. Some of its pages have no colocalised signals.

## Ancestry breakdown

We estimate the breakdown from the study's allele frequencies. It gives shares of ancestry, not of participants: a study of people with mixed ancestry and a study that combines two groups can look the same. Small shares can be error in the estimate.

## Layout

- **Dense:** every GWAS in the store shares one list of variants, with a value or a gap for each.
- **Ragged:** each GWAS keeps its own list of variants, so the lists can differ.
- **Hybrid:** GWASs share one list, as in a dense store. Variants a study has beyond that list are kept separately, and are never imputed.

## Post GWAS summary imputation

Imputed variants were not in the study's results. We estimate them from nearby variants and a reference panel, a method called summary statistics imputation.

Each imputed variant has a predicted r², called `r2_pred`, from 0 to 1. It says how well the variants the study did measure predict this one in the reference panel. The plot shows it by minor allele frequency in the reference panel:

- the dot is the mean
- the box holds the middle half of the variants
- the line runs from the 5th to the 95th percentile.

Rare variants are usually predicted less well. The plot leaves out frequencies with fewer than 100 imputed variants.

`r2_pred` is a prediction from the panel, and it can be wrong:

- We tested it against values that studies had measured. With our European reference panel it was close in the European GWAS Catalog store, and can be somewhat high in others, such as FinnGen. With the small East Asian and African panels we used at first, it was much too high, most of all between 0.5 and 0.8.
- We now use different panels for ancestries other than European, but have not shown that it is accurate for them. Pages that use them say that values may be too high.
- It can also be wrong where the study's population differs from the panel's.

Be careful with a strong association at a variant with a low value. You can filter on it, as you would on an imputation INFO score.

## Checks

A check that could not be made says so. Passing a check does not show that a GWAS has no faults.

**Allele frequencies** compares the study's frequencies with a reference. A pass means they show no sign of being for the wrong allele. It does not show that the effects point the right way. The check can't be made when the study gave no frequencies that can be compared reliably.

**Effects and p-values** takes a sample of variants and works out p-values from the effects and standard errors. A pass means they are typically close to the study's own p-values. It cannot show a wrong direction, or a wrong scale that the effects and standard errors share.

**Genome coverage** looks for gaps: regions of 3 Mb or more where the study has under 5% of the variants we would expect. Imputation can fill a gap, but it has little nearby to work from, so filter on `r2_pred` there. A study can have gaps because its authors left regions out, or because part of its file is missing. A pass means we found none. We can only check regions where we would expect at least 20 variants for each Mb, so a study with few observed variants may be checked in part, or not at all. We don't check chromosome X, regions around centromeres, or studies that hold only chosen regions.

## Corrections and conversions

These are the faults we found and corrected, in the study's own file or in an earlier release of ours. "None recorded" means that our records hold no correction. It does not mean there is no fault.

Positions are all on GRCh38. The page says where we converted them from GRCh37.

## Effects

Most effects are per standard deviation of the trait, or log odds ratios or log hazard ratios. The page gives the scale the source used, and what we did to change it.
