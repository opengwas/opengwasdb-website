---
title: What's changing
lede: OpenGWAS is moving to a new system, with new data, new IDs and new software. The current system keeps running until 31 March 2027.
---

This page is a summary. The [announcement](https://blog.opengwas.io/posts/new-opengwas/) gives the reasons and the full list of changes.

## Timeline

| Date | What happens |
|---|---|
| Until 25 January 2027 | The current system stays the default, at [opengwas.io](https://opengwas.io). |
| 25 January 2027 | The new system is due to become the default. The current website is due to move to `legacy.opengwas.io`. |
| 31 March 2027 | The current system is retired and its API is switched off. |

After 31 March, ieugwasr, ieugwaspy and older versions of TwoSampleMR will stop returning data, because they call the current API.

## What's different

|  | Current system | New system |
|---|---|---|
| Unit of data | Datasets, in batches such as `ieu-a` and `ukb-b` | GWASs, in stores such as `OGS-00009` |
| Genome build | hg19 | hg38 |
| Variant ID | rsID | Chromosome, position, reference and alternative allele (`chr:pos:REF:ALT`). You can still look variants up by rsID |
| Missing variants | LD proxies, found when you query | Imputed when most genome-wide stores are built, and marked as imputed. LD proxies are still available if you ask for them |
| Effect sizes | Mixed scales | Per standard deviation for continuous traits, log odds or log hazard ratio for others, with a few exceptions |
| Ancestry | As the study reported it | Assigned from the data where possible |
| R and Python packages | ieugwasr and ieugwaspy | [opengwasr](https://github.com/opengwas/opengwasr) and [opengwaspy](https://github.com/opengwas/opengwaspy) |

**Expect different results.** Rerunning an old script on the new system won't always give the same answer, because the variants, LD reference panels and effect scales have changed.

**The number of GWASs differs too.** The two systems count different collections: some datasets are replaced by a newer release, and others are still being moved. The [Data](/data/) page lists what the new catalogue holds today.

## Legacy IDs

Legacy dataset IDs such as `ieu-a-2` are not used on this website. We are mapping old IDs to new ones for the [analysis tools](/tools/), but not every ID will have an equivalent. Until 31 March 2027 you can still look a legacy ID up in the current system.

## Your account and token

Your OpenGWAS account stays the same. For now, you still sign in and create your token (JWT) at [api.opengwas.io](https://api.opengwas.io), as you do today. Sign-in will move to the new system later, and we will say here when it does.

## Moving your code

- **TwoSampleMR:** a new release will use the new system by default.
- **ieugwasr:** the [migration guide](https://blog.opengwas.io/opengwasr/articles/migrating-from-ieugwasr.html) lists each function and its replacement in opengwasr.
- **gwasvcf:** opengwasr replaces it too, and reads downloaded stores instead of GWAS-VCF files.
- **pygwasvcf:** [ogquery](https://github.com/opengwas/ogquery) reads downloaded stores from Python. It does not read GWAS-VCF files.
- **ieugwaspy:** opengwaspy will have a layer that works like ieugwaspy.

## Archived legacy data

The new system doesn't use GWAS-VCF files. The existing files will stay downloadable for a limited time after 31 March 2027, and we will give notice before removing them.

## Questions

Email [ieu-opengwas@bristol.ac.uk](mailto:ieu-opengwas@bristol.ac.uk).
