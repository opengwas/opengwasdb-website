---
title: About OpenGWAS
lede: OpenGWAS collects published GWAS summary statistics, harmonises them, imputes missing variants where it can, and releases them as compact stores.
---

## How it works

1. **Collect.** Published summary statistics from large studies and consortia, each recorded with where it came from.
2. **Harmonise.** Alleles are aligned to one reference, quality checked, and each analysis is assigned an ancestry group where its data allow it.
3. **Complete.** In most genome-wide stores, missing variants are imputed from a reference panel matched to the analysis's ancestry. Imputed values are always marked as imputed.
4. **Release.** Each store is checked, then published with its own ID, such as `OGS-00009`. Each analysis has an ID within its store.

[How it works](/how-it-works/) shows how fast the stores are to query, what imputation adds and how small they are.

## The catalogue

The [Data](/data/) page lists every analysis in the current catalogue. You can search the list there or download it. Downloads of the stores themselves are coming later. [What's changing](/transition/) explains how it differs from the previous OpenGWAS.

## Who runs it

OpenGWAS is run by the MRC Integrative Epidemiology Unit at the University of Bristol. Contact us at [ieu-opengwas@bristol.ac.uk](mailto:ieu-opengwas@bristol.ac.uk).

## How to cite

A paper describing the new stores is in preparation. Until it is published, please cite:

- Elsworth B, Lyon M, Alexander T, *et al.* The MRC IEU OpenGWAS data infrastructure. bioRxiv 2020. [doi:10.1101/2020.08.10.244293](https://doi.org/10.1101/2020.08.10.244293)

If you used the current OpenGWAS API or GWAS-VCF files, the [terms of use](/legal/terms/) list further papers to cite.

Please also cite the original study for each analysis you use. Each analysis's page links to its publication.

## Development

The stores are built in the open. The [OpenGWAS stores project site](https://blog.opengwas.io/opengwasdb-stores/) tracks how each store release is built and checked, and the code is on [GitHub](https://github.com/opengwas).
