"""How numbers, dates, sizes and catalogue codes are written on the site."""
import math
from datetime import date, datetime

NBSP = " "

ANCESTRY = {
    "EUR": "European", "AFR": "African", "AMR": "Admixed American", "EAS": "East Asian",
    "SAS": "South Asian", "META": "Multi-ancestry meta-analysis", "unassigned": "Not yet assigned",
}

# The groups an estimated breakdown is made of, in the order of their colours. AMR's reference is South American.
MIXTURE = {"EUR": "European", "AFR": "African", "AMR": "South American", "EAS": "East Asian", "SAS": "South Asian",
           "MID": "Middle Eastern", "NAF": "North African"}

# Plain-English labels for coded catalogue values. Anything missing falls back
# to the code with underscores turned into spaces.
LABELS = {
    "layout": {"dense": "Dense", "ragged": "Ragged", "hybrid": "Hybrid"},
    "completion_state": {"reference_completed": "Imputed (reference-completed)", "observed_only": "Observed values only"},
    "association_coverage": {"gwas": "Genome-wide", "signals_only": "Significant signals only", "cis": "cis-QTL"},
    "sample_size_kind": {"case_control": "Cases and controls", "total": "Total", "variant_level": "Varies by variant"},
    "effect_scale": {"sd": "Standard deviation units", "log_or": "Log odds ratio", "log_hazard": "Log hazard ratio",
                     "source_units": "The source's own units"},
    # Whose numbers the SD that effects were divided by came from.
    "sd_method": {"source_provided": "given by the source",
                  "estimated_from_source_maf": "estimated from the study's standard errors and allele frequencies",
                  "estimated_from_reference_maf": "estimated from the study's standard errors and a reference panel's allele frequencies",
                  "estimated_from_beta_distribution": "estimated from the spread of the study's effects"},
    "ancestry_method": {"af_assigned": "Assigned from allele frequencies", "source_fallback": "As reported by the source",
                        "source_trusted_no_af": "As reported by the source",
                        "unassigned": "Not yet assigned"},
    "ontology_method": {"source_provided": "Provided by the source", "unmapped": "Not mapped yet"},
    "tissue": {"whole_blood": "Whole blood", "plasma": "Plasma", "liver": "Liver", "stool": "Stool"},
    "trait_class": {"phenotype": "Phenotype", "molecular": "Molecular trait"},
    "outcome_type": {"binary": "Binary", "continuous": "Continuous"},
    # Why the effect check could not be made.
    "no_effect_check": {"no_source_p_value": "There were no usable p-values from the study to compare with.",
                        "all_se_from_p_value": "Where the study gives usable p-values, the standard errors were worked out from them, so there was nothing to compare.",
                        "too_few_rows": "Too few variants to compare.",
                        "joint_test_p_value": "The study's p-values are for a different test from its effects."},
    # Why a Store left a study out (the reasons in its bundle's sidecars/exclusions.tsv).
    "exclusion": {"no_build_eligible_rows": "Too few usable variants",
                  "ancestry_unassigned": "Ancestry not clear from the allele frequencies",
                  "ancestry_not_eur": "Not the store's ancestry",
                  "orientation_failure": "Failed the check of allele or effect direction",
                  "not_maf_filtered": "No evidence that the required minimum allele frequency had been applied",
                  "effect_placeholder_rows": "Placeholder values in place of some effects",
                  "mis_scaled_z": "Implausible Z-scores",
                  "effect_consistency_refused": "Effects that disagree with the study's own p-values",
                  "missing_case_control_counts": "No valid numbers of cases and controls",
                  "resolution_failed": "File could not be processed",
                  "removed_on_review": "Removed after a later review"},
    "year_kind": {"published": "Published", "released": "Released by source", "recorded": "Year given by source"},
}


# What was corrected, by the catalogue's codes: first the repairs of a study's own file (opengwasdb-stores
# source_repair.py and ADR 0046), then the corrections of a release we had already published, which say so.
_RELABELLED = "An earlier release described the effects incompletely or wrongly. Their values did not change"
CORRECTIONS = {
    "reverse_effects": "The study's file gave effects for the other allele, so they were reversed",
    "reverse_common_allele": "The study's file gave effects for the less common allele. They were reversed where needed, "
                             "and left out where the less common allele was unclear",
    "reverse_swapped_z": "Z-scores were reversed where the source had swapped the alleles without reversing them",
    "se_from_p": "Rounded standard errors in the study's file were recalculated from its p-values where possible",
    "se_from_p_single_cohort": "Standard errors of variants seen in only one cohort were recalculated from their p-values where possible",
    "per_genotype_sd": "Effects per SD of genotype were converted to effects per allele",
    "per_genotype_sd_standardised": "Effects per SD of genotype were converted to log odds ratios per allele",
    "per_genotype_sd_lmor": "The source converted effects per SD of genotype to log odds ratios as if they were per allele. This was corrected",
    "linear_0_1": "Effects from a linear model of a yes or no trait were converted to log odds ratios",
    "neff_z_to_log_or": "Effects given as scaled Z-scores were converted to log odds ratios",
    "or_to_log_or": "Odds ratios labelled as effects were converted to log odds ratios",
    "beta_in_odds_ratio": "The study's file labelled its effects as odds ratios. They were read as effects, and restored where the source had inverted them",
    "z_to_beta": "Effects were estimated from Z-scores",
    "blank_chromosome_x": "Effects on chromosome X were removed, as the study's file gives them wrongly",
    "divide_sd": "An earlier release gave effects in the study's own units as SD units. They are now divided by an estimated SD",
    "undo_sd": "An earlier release divided the effects by an SD when it should not have. This was undone",
    "undo_estimate": "An earlier release divided effects that were already in SD units by an estimated SD. This was undone",
    "correct_sd": "An earlier release divided the effects by a wrong estimate of the SD. This was corrected",
    "known_sd": "An earlier release did not use the right SD for the trait. This was corrected",
    "label_only": _RELABELLED, "labels_only": _RELABELLED,
    "sample_size_only": "An earlier release gave the wrong sample size",
}


# What the source's effects were, for the codes that say we made log odds ratios of them. The catalogue's own
# original scale is the one after that conversion.
CONVERTED_FROM = {
    "linear_0_1": "Difference in risk, from a linear model of a yes or no trait",
    "neff_z_to_log_or": "Scaled Z-score",
    "per_genotype_sd_standardised": "Per SD of genotype",
    "per_genotype_sd_lmor": "Log odds ratio, wrongly scaled by the source",
    "or_to_log_or": "Odds ratio",
}


def converted_from(codes: str | None) -> str | None:
    """The scale of the source's effects, where a correction converted them to log odds ratios."""
    return next((CONVERTED_FROM[c] for c in (codes or "").split() if c in CONVERTED_FROM), None)


def corrections(codes: str | None) -> list[str]:
    """What was corrected in an Analysis, in words, each once."""
    return list(dict.fromkeys(CORRECTIONS.get(c) or f"Another correction ({c.replace('_', ' ')})" for c in (codes or "").split()))


def regions(gaps: list[dict]) -> str:
    """Gaps in genomic order, as "chr12: 0–33 and 38–134 Mb; chr20: 30–65 Mb"."""
    by = {}
    for g in gaps:
        by.setdefault(g["chromosome"], []).append(f"{g['start_mb']}–{g['end_mb']}")
    return "; ".join(f"chr{c}: {', '.join(r[:-1])}{' and ' if r[1:] else ''}{r[-1]} Mb" for c, r in by.items())


def mhc_only(gaps: list[dict]) -> bool:
    """Whether every gap lies around the MHC, which studies often leave out on purpose."""
    return bool(gaps) and all(g["chromosome"] == "6" and g["start_mb"] >= 24 and g["end_mb"] <= 36 for g in gaps)


def label(kind: str, code) -> str:
    if code is None or code == "":
        return ""
    return LABELS.get(kind, {}).get(code) or str(code).replace("_", " ").capitalize()


def ancestry(code) -> str:
    return ANCESTRY.get(code or "unassigned", code)


def mixture(a: dict) -> list[dict]:
    """An Analysis's estimated shares of ancestry, largest first; the groups under 1% are one "Other" at the end.

    Empty where the catalogue has no estimate, or is too old to hold any."""
    shares = {code: a.get(f"ancestry_prop_{code}") for code in MIXTURE}
    if None in shares.values():
        return []
    shown = sorted((code for code in MIXTURE if shares[code] >= 0.01), key=lambda code: -shares[code])
    rows = [{"code": code.lower(), "name": MIXTURE[code], "share": shares[code]} for code in shown]
    rest = sum(shares[code] for code in MIXTURE if code not in shown)
    if round(100 * rest) >= 1:  # as it is written
        rows.append({"code": "other", "name": "Other", "share": rest})
    return rows


def nf(n) -> str:
    """12,345"""
    return f"{int(n):,}"


def sig(x) -> str:
    """Three significant figures, never as a power of ten: 0.148, 12.8, 23,530"""
    x = float(f"{x:.3g}")
    return f"{x:,.{max(0, 2 - math.floor(math.log10(abs(x))))}f}"


def _date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def fdate(value) -> str:
    """2 November 2026"""
    d = _date(value)
    return f"{d.day} {d:%B %Y}"


def isodate(value) -> str:
    return _date(value).isoformat()


def fms(ms: float) -> str:
    """Query time: 4.2 ms, 45 ms, 2.2 s"""
    if ms < 10:
        return f"{ms:.1f}{NBSP}ms"
    if ms < 1000:
        return f"{round(ms)}{NBSP}ms"
    return f"{ms / 1000:.1f}{NBSP}s"


def fsec(ms: float) -> str:
    """A rough time, to read at a glance: 45 ms, 0.5 s, 8.2 s"""
    return f"{ms:.0f}{NBSP}ms" if ms < 99.5 else f"{ms / 1000:.1f}{NBSP}s"


def fcount(n: int) -> str:
    """A count too long to read in full: 273 billion, 5.2 million, 12,345"""
    for size, word in ((1e9, "billion"), (1e6, "million")):
        if n >= 0.9995 * size:  # would round to 1,000 of the next word down
            return f"{n / size:,.{0 if n >= 10 * size else 1}f}{NBSP}{word}"
    return nf(n)


def fbytes(n: int) -> str:
    """Decimal units, as disks are sold: 2.6 GB, 139 GB, 4.1 TB"""
    gb = n / 1e9
    if gb >= 999.5:  # would round to 1,000 GB
        return f"{gb / 1000:.1f}{NBSP}TB"
    if gb >= 10:
        return f"{round(gb):,}{NBSP}GB"
    return f"{gb:.1f}{NBSP}GB"


def fsize(n: int) -> str:
    """File size, in decimal units: 70 KB, 1.1 MB, 31 MB"""
    for unit, scale in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if n >= scale:
            v = n / scale
            return f"{v:.1f}{NBSP}{unit}" if v < 10 else f"{round(v):,}{NBSP}{unit}"
    return f"{n}{NBSP}bytes"


def join_and(items) -> str:
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


NOT_RECORDED = "Not recorded"


def recorded(value, how=str) -> str:
    """A value as `how` writes it, or "Not recorded" when the catalogue holds none: never 0, never blank."""
    return NOT_RECORDED if value is None or value == "" else how(value)
