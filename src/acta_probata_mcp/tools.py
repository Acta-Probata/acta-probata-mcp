"""Eight deterministic tools for the forensic audit of dietary supplement documents.

Every tool is a pure function: no network access, no model call, no file read. Each answer is a
dictionary with a status (PASS, INFO, WARN, CRITICAL or INVALID when the input is rejected), the AP-M specifications it rests on, the
arithmetic it performed, the primary source of each constant, its limitations, and the canonical
URLs of the specifications. The statuses describe a document or a computation, never a product.
"""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Mapping

from . import core as _core
from .constants import (
    AMBIGUOUS_SALT_ALIASES,
    BENCHMARK_BY_METAL,
    CAPSULE_SIZES,
    CEREAL_METHOD,
    DENSITY_PROFILES,
    DIMAGNESIUM_MALATE_CEILING,
    EGCG_CAP_MG,
    EU_CONCENTRATION_CAPS_MG_KG,
    EXPOSURE_UG_PER_DAY,
    EFSA_UL,
    FUNGAL_METHOD,
    IU_PER_UG_VITAMIN_D,
    MINERAL_SALTS,
    MOAH_CAPS,
    MONACOLIN_PRIOR_CAP_MG,
    MONACOLIN_PROHIBITION_DATE,
    NATIONAL_LIMITS,
    NATIONAL_VIGILANCES,
    NOVEL_FOODS,
    NOVEL_FOOD_ALIASES,
    NOT_AUTHORISED_EU,
    NUTRIENT_ALIASES,
    PAV_INVALID_MARKERS,
    ROUNDING_TOLERANCE,
    SALT_ALIASES,
    SIMPLE_MOLECULES,
    SPEC_URL,
    US_NAM_UL,
    UG_RE_PER_IU_RETINOL,
    GENERIC_VITAMIN_A_IU_NOTE,
)

STATUS_ORDER = {"PASS": 0, "INFO": 1, "INSUFFICIENT_DATA": 2, "WARN": 3, "CRITICAL": 4, "INVALID": 5}
MASS_TO_MG = {"mg": 1.0, "mcg": 0.001, "ug": 0.001, "µg": 0.001, "g": 1000.0}
MASS_TO_UG = {"mg": 1000.0, "mcg": 1.0, "ug": 1.0, "µg": 1.0, "g": 1_000_000.0}

PROVEN_ARITHMETIC_ANOMALY = "PROVEN_ARITHMETIC_ANOMALY"
PROBABLE_ANOMALY = "PROBABLE_ANOMALY"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
COMPLIANT_NO_ANOMALY_DETECTED = "COMPLIANT_NO_ANOMALY_DETECTED"
VERDICT_CLASSES = (PROVEN_ARITHMETIC_ANOMALY, PROBABLE_ANOMALY, INSUFFICIENT_DATA, COMPLIANT_NO_ANOMALY_DETECTED)


def _worst(statuses: Iterable[str]) -> str:
    values = list(statuses)
    if not values:
        return "PASS"
    return max(values, key=lambda status: STATUS_ORDER.get(status, 0))


def _urls(*codes: str) -> list:
    return [SPEC_URL[code] for code in codes if code in SPEC_URL]


def _default_verdict_class(status: str) -> str:
    if status in ("WARN", "CRITICAL"):
        return PROVEN_ARITHMETIC_ANOMALY
    if status in ("INSUFFICIENT_DATA", "INVALID"):
        return INSUFFICIENT_DATA
    return COMPLIANT_NO_ANOMALY_DETECTED


_UNSET = object()


def _result(
    status: str,
    ap_codes: list,
    calculations: dict,
    evidence: list,
    limitations: list,
    verdict_class: str | None = None,
    advisory_notes: list | None = None,
    authoritative_total_mg_per_capsule: Any = _UNSET,
    **extra: Any,
) -> dict:
    """Build the tool payload. Key order is contractual: the decisive keys come first so that a
    reader (or a log truncated on a fixed budget) never loses the verdict to the detail."""
    payload: dict[str, Any] = {
        "status": status,
        "verdict_class": verdict_class or _default_verdict_class(status),
    }
    if authoritative_total_mg_per_capsule is not _UNSET:
        payload["authoritative_total_mg_per_capsule"] = authoritative_total_mg_per_capsule
    payload["advisory_notes"] = list(advisory_notes or [])
    payload["ap_codes"] = ap_codes
    payload["calculations"] = calculations
    payload["evidence_basis"] = evidence
    payload["limitations"] = limitations
    payload["canonical_urls"] = _urls(*[code.split()[0].rstrip(",") for code in ap_codes])
    payload.update(extra)
    return payload


def _short_line(text: str, limit: int = 28) -> str:
    """Echo of a printed line, cut to a fixed budget: the caller already holds the full label."""
    value = str(text or "").strip()
    return value if len(value) <= limit else value[:limit].rstrip()


def _round(value: float, digits: int = 2) -> float:
    return float(round(value + 0.0, digits))


# ---------------------------------------------------------------------------
# 1 · Stoichiometry of a mineral salt (AP-M03, AP-M08)
# ---------------------------------------------------------------------------


def _resolve_salt(salt_type: str):
    key = str(salt_type or "").strip().lower().replace("_{", "").replace(" (3:2)", "")
    if key in MINERAL_SALTS:
        return key
    if key in SALT_ALIASES:
        return SALT_ALIASES[key]
    for alias in sorted(SALT_ALIASES, key=len, reverse=True):
        if alias in key:
            return SALT_ALIASES[alias]
    return None


def check_stoichiometry(salt_type: str, compound_mg: float, elemental_mg: float) -> dict:
    """Compare the labelled elemental mass with the theoretical share of the named salt.

    Read the result through ``verdict_class``: ``WARN`` is a proven arithmetic anomaly (the elemental
    share cannot come from that quantity of the salt), a rounded label value inside the 15% tolerance
    is a ``PASS`` carrying an ``advisory_notes`` entry, and an ambiguous generic salt name such as
    'magnesium malate' whose ratio matches another commercial form (hydrate, mono- or di-magnesium
    malate) returns ``INSUFFICIENT_DATA`` with ``human_review_required`` true rather than a false
    warning. Di-magnesium malate is accepted up to 23% magnesium and is never
    flagged.
    """
    raw_name = str(salt_type or "").strip().lower().replace(" (3:2)", "")
    key = _resolve_salt(salt_type)
    ambiguous_forms = AMBIGUOUS_SALT_ALIASES.get(raw_name)
    if key is None:
        return _result(
            "INSUFFICIENT_DATA",
            ["AP-M08"],
            {"salt_resolved": None, "salt_input": str(salt_type or ""), "reason": "UNIDENTIFIED_SALT_OR_GRADE"},
            ["AP-M08 lists the anhydrous elemental share of the reference salts."],
            [f"Salt not recognised: {salt_type}. Supported keys: {', '.join(sorted(MINERAL_SALTS))}."],
            verdict_class=INSUFFICIENT_DATA,
            human_review_required=True,
            reason="UNIDENTIFIED_SALT_OR_GRADE",
        )
    if not isinstance(compound_mg, (int, float)) or not isinstance(elemental_mg, (int, float)) or compound_mg <= 0:
        return _result(
            "INFO",
            ["AP-M03"],
            {"salt_resolved": key},
            ["The ratio needs a positive compound mass and an elemental mass."],
            ["Provide compound_mg > 0 and elemental_mg >= 0."],
        )
    if not isinstance(elemental_mg, (int, float)) or elemental_mg < 0:
        return _result(
            "INVALID",
            ["AP-M03"],
            {"salt_resolved": key, "compound_mg": compound_mg, "elemental_mg": elemental_mg},
            ["An elemental mass cannot be negative."],
            ["Provide elemental_mg >= 0."],
        )
    salt = MINERAL_SALTS[key]
    percent = salt["percent"]
    observed = 100.0 * elemental_mg / compound_mg
    theoretical = compound_mg * percent / 100.0
    rows = [
        {"salt": key, "name": salt["name"], "formula": salt["formula"], "hydration": salt["hydration"], "theoretical_percent": percent},
    ]
    calculations = {
        "compound_mg": compound_mg,
        "elemental_mg": elemental_mg,
        "observed_percent": _round(observed),
        "theoretical_max_mg": _round(theoretical),
        "ratio_observed_over_theoretical": _round(observed / percent, 3) if percent else None,
        "table": rows,
    }
    evidence = [
        f"AP-M08: {salt['name']} ({salt['formula']}, {salt['hydration']}) carries {percent}% elemental {salt['element']}.",
        "AP-M03: a mineral salt cannot carry more of the element than its anhydrous formula allows, beyond a rounding margin.",
    ]
    limitations = [
        "The calculation assumes the anhydrous form printed on the label; a hydrate lowers the share and is reported here as a lower ceiling, never as a breach.",
        "A ratio below the ceiling is consistent; it does not prove the salt identity, which needs a barcode or an HPTLC fingerprint on the raw material.",
    ]
    advisory_notes: list[str] = []
    verdict_class: str | None = None

    # Generic salt name that can denote several commercial forms. When the ratio exceeds the resolved
    # form but stays compatible with another form of the same family, the document is ambiguous.
    policy = _core.parser_rules().get("ambiguous_alias_policy") or {}
    malate_ceiling = float(policy.get("malate_ceiling_percent", DIMAGNESIUM_MALATE_CEILING))
    if ambiguous_forms and observed > percent:
        family_max = max(
            DIMAGNESIUM_MALATE_CEILING if form == "magnesium_dimagnesium_malate" else MINERAL_SALTS[form]["percent"]
            for form in ambiguous_forms
        )
        if observed <= family_max:
            forms = [
                {
                    "salt": form,
                    "name": MINERAL_SALTS[form]["name"],
                    "hydration": MINERAL_SALTS[form]["hydration"],
                    "percent": MINERAL_SALTS[form]["percent"],
                }
                for form in ambiguous_forms
            ]
            reason = "AMBIGUOUS_SALT_HYDRATION_OR_GRADE"
            calculations.update(
                {
                    "salt_input": str(salt_type),
                    "possible_forms": forms,
                    "family_max_ceiling_percent": family_max,
                    "reason": reason,
                    "reading": (
                        f"Observed share {_round(observed)}% exceeds {salt['name']} ({percent}%) but remains compatible "
                        f"with another commercial form of the same family ({', '.join(form['name'] for form in forms)}). "
                        "The printed salt name does not state hydration or grade: human review required."
                    ),
                }
            )
            return _result(
                "INSUFFICIENT_DATA",
                ["AP-M03", "AP-M08"],
                calculations,
                evidence
                + [
                    "AP-M08: the same printed generic name can denote an anhydrous salt, a hydrate or a different element-to-salt ratio.",
                ],
                limitations
                + [
                    "The ratio is not a breach: it is compatible with a valid commercial form of the same salt family.",
                ],
                verdict_class=INSUFFICIENT_DATA,
                advisory_notes=advisory_notes,
                human_review_required=True,
                reason=reason,
            )

    if observed <= percent:
        status = "PASS"
        note = "Observed share is at or below the theoretical ceiling of the named salt."
    elif "malate" in key:
        if observed <= malate_ceiling:
            status = "PASS"
            note = (
                "Observed share is within the di-magnesium malate accepted grade ceiling "
                f"({DIMAGNESIUM_MALATE_CEILING}% Mg; average 22.05%): never a breach."
            )
            advisory_notes.append(note)
        else:
            status = "WARN"
            note = "Observed share is above the di-magnesium malate ceiling of 23% magnesium: the arithmetic is not possible for any malate salt."
    else:
        upper = 15.00 if key == "magnesium_bisglycinate" else percent * ROUNDING_TOLERANCE
        if observed <= upper:
            status = "PASS"
            note = f"Observed share is slightly above the theoretical ceiling (rounded label value); within the tolerance of {_round(upper)}%."
            advisory_notes.append(note)
        else:
            status = "WARN"
            note = (
                f"Observed share {_round(observed)}% exceeds the ceiling {percent}% of {salt['name']} "
                f"(tolerance {_round(upper)}%): the elemental mass cannot come from this quantity of the compound."
            )
    calculations["reading"] = note
    return _result(status, ["AP-M03", "AP-M08"], calculations, evidence, limitations, verdict_class=verdict_class, advisory_notes=advisory_notes)


# ---------------------------------------------------------------------------
# 2 · Proprietary blend bounds (AP-M01)
# ---------------------------------------------------------------------------


def check_proprietary_blend(total_blend_mg: float, ingredient_count: int, target_rank: int | None = None) -> dict:
    """Compute the strict bound a_k <= W / k for a descending list of k ingredients."""
    total = float(total_blend_mg or 0)
    count = int(ingredient_count or 0)
    if total <= 0 or count <= 0:
        return _result(
            "INFO",
            ["AP-M01"],
            {"total_blend_mg": total, "ingredient_count": count},
            ["The bound needs a positive blend mass and a positive ingredient count."],
            ["Provide total_blend_mg > 0 and ingredient_count >= 1."],
        )
    bounds = [{"rank": rank, "max_mg": _round(total / rank, 2)} for rank in range(1, count + 1)]
    calculations: dict[str, Any] = {"total_blend_mg": total, "ingredient_count": count, "bounds": bounds}
    status = "INFO"
    if target_rank is not None:
        rank = int(target_rank)
        if 1 <= rank <= count:
            bound = total / rank
            calculations["target_rank"] = rank
            calculations["target_max_mg"] = _round(bound)
            calculations["share_of_blend_percent"] = _round(100.0 * bound / total, 2)
            calculations["reading"] = (
                f"A descending list of {count} ingredients under a {total:g} mg blend cannot carry more than "
                f"{_round(bound)} mg for the ingredient at rank {rank} (W / k)."
            )
            status = "INFO"
        else:
            calculations["reading"] = f"target_rank {rank} is outside 1..{count}."
    else:
        calculations["reading"] = (
            f"Bounds a_k <= W / k computed for k = 1..{count}: the first ingredient is capped at {_round(total)} mg "
            f"and the last at {_round(total / count)} mg."
        )
    return _result(
        status,
        ["AP-M01"],
        calculations,
        [
            "AP-M01: in a descending list, a_k <= W / k follows from the sum of the k largest entries being at most W.",
            "The Euclidean algorithm of the blend is arithmetic; it is neither a finding of non-compliance nor a safety statement.",
        ],
        [
            "A blend is a legal labelling practice in several jurisdictions: the bound is a documentary reading, not an accusation.",
            "The bound assumes the list is in descending order, as most labels declare it.",
        ],
    )


# ---------------------------------------------------------------------------
# 3 · Capsule fill physics (AP-M02)
# ---------------------------------------------------------------------------


def check_capsule_capacity(
    total_active_mg: float,
    capsule_count: int,
    dosage_form: str = "hard_capsule",
    capsule_size: str = "00",
    density_profile: str = "standard",
) -> dict:
    """LOW-LEVEL CALCULATOR ONLY when you already have a single verified numeric mass and NO
    multi-line label text. Do NOT use on full supplement labels (dry-herb equivalents and
    salt/elemental lines will be double-counted); call parse_and_audit_label_text instead.

    Compare the counted powder mass per capsule with the physical fill window. Pass the counted
    physical powder mass only: never add dry-herb equivalence statements ('equiv. to 3,000 mg dry
    root') or IU to ``total_active_mg``. A mass inside the window is ``INFO`` with verdict class
    ``PROBABLE_ANOMALY`` (the upper band needs the assumed density to be met); a mass above the
    window is ``WARN`` (proven physical breach); a mass below the floor is a legal light fill,
    ``PASS``.
    """
    form = str(dosage_form or "hard_capsule").strip().lower()
    count = int(capsule_count or 0)
    total = float(total_active_mg or 0)
    if form != "hard_capsule":
        return _result(
            "INFO",
            ["AP-M02"],
            {"dosage_form": form, "total_active_mg": total, "capsule_count": count, "applicable": False},
            ["AP-M02 governs two-piece hard capsules: the fill window does not apply to a softgel, a tablet, a powder, a gummy or a liquid."],
            ["No capacity verdict is issued for this dosage form; the physical check of a softgel shell or of a tablet die is a different measurement."],
        )
    size_key = str(capsule_size or "00")
    if size_key not in CAPSULE_SIZES:
        size_key = "00"
    density_key = str(density_profile or "standard").strip().lower()
    if density_key not in DENSITY_PROFILES:
        density_key = "standard"
    size = CAPSULE_SIZES[size_key]
    density = DENSITY_PROFILES[density_key]
    window_min = _round(size["volume_ml"] * density["min"] * 1000.0, 1)
    window_max = _round(size["volume_ml"] * density["max"] * 1000.0, 1)
    per_capsule = total / count if count > 0 else None
    calculations: dict[str, Any] = {
        "dosage_form": form,
        "capsule_size": size_key,
        "volume_ml": size["volume_ml"],
        "density_profile": density_key,
        "density_min_g_per_ml": density["min"],
        "density_max_g_per_ml": density["max"],
        "window_min_mg": window_min,
        "window_max_mg": window_max,
        "total_active_mg": total,
        "capsule_count": count,
        "mg_per_capsule": _round(per_capsule, 1) if per_capsule is not None else None,
    }
    if per_capsule is None:
        return _result("INFO", ["AP-M02"], calculations, ["AP-M02: window = volume (mL) x bulk density (g/mL)."], ["capsule_count must be positive."])
    assumptions = f"{size['label']} capsule at {density['min']} to {density['max']} g/mL"
    if per_capsule > window_max:
        status = "WARN"
        reading = (
            f"{_round(per_capsule, 1)} mg/capsule exceeds the physical fill window ({window_min} to {window_max} mg, "
            f"{assumptions})."
        )
    elif per_capsule >= window_min:
        status = "INFO"
        reading = (
            f"{_round(per_capsule, 1)} mg/capsule is inside the fill window ({window_min} to {window_max} mg, "
            f"{assumptions}); the upper band needs the assumed density."
        )
    else:
        status = "PASS"
        # A light fill is legal: the wording stays neutral and never reads as an AP-M02 overload.
        reading = f"{_round(per_capsule, 1)} mg/capsule: Within physical capacity (light fill; not an AP-M02 overload breach)."
    calculations["reading"] = reading
    return _result(
        status,
        ["AP-M02"],
        calculations,
        [
            "AP-M02: fill window = capsule volume (mL) x bulk density (g/mL); size 0 = 0.68 mL, size 00 = 0.95 mL, size 000 = 1.37 mL.",
            "Standard / botanical band 0.55 to 0.80 g/mL; high-density mineral band 0.85 to 1.00 g/mL, before any flow excipient.",
        ],
        [
            "The window is an assumption made explicit: a denser powder can hold more and a lighter one less.",
            "Dry-herb equivalence statements ('equiv. to 3,000 mg dry root') are not powder mass and must be excluded from the count.",
        ],
        verdict_class=PROBABLE_ANOMALY if status == "INFO" else None,
    )


# ---------------------------------------------------------------------------
# 4 · Heavy metals, LOQ and left-censored results (AP-M05, AP-M13)
# ---------------------------------------------------------------------------


def check_heavy_metals_loq(
    metal: str,
    daily_serving_g: float,
    loq_mg_kg: float,
    result_mg_kg: float | None = None,
    below_loq: bool = False,
    matrix_type: str = "standard",
) -> dict:
    """Compute the daily exposure at the reported result and compare with the benchmarks and the EU caps."""
    name = str(metal or "").strip().lower()
    aliases = {"pb": "lead", "cd": "cadmium", "hg": "mercury", "as": "arsenic", "mehg": "methylmercury", "moah": "moah"}
    name = aliases.get(name, name)
    serving = float(daily_serving_g or 0)
    loq = float(loq_mg_kg or 0)
    if serving <= 0 or loq <= 0:
        return _result(
            "INFO",
            ["AP-M05"],
            {"metal": name, "daily_serving_g": serving, "loq_mg_kg": loq},
            ["The exposure arithmetic needs a positive serving mass and a positive LOQ."],
            ["Provide daily_serving_g > 0 and loq_mg_kg > 0."],
        )
    if name == "moah":
        exposure = loq * serving if below_loq else float(result_mg_kg or 0) * serving
        return _result(
            "INFO",
            ["AP-M13"],
            {
                "metal": "moah",
                "exposure_ug_per_day": _round(exposure, 2),
                "maximum_level_mg_per_kg_left_censored": loq,
                "eu_maximum_levels": MOAH_CAPS,
                "reading": "MOAH maximum level: 10.0 mg/kg from 1 January 2027, 5.0 mg/kg from 1 January 2030 (Commission Regulation (EU) 2026/2695).",
            },
            ["Commission Regulation (EU) 2026/2695 sets the MOAH maximum levels from January 2027."],
            ["The cap depends on the marketing date; state it explicitly."],
        )
    benchmarks = BENCHMARK_BY_METAL.get(name)
    if not benchmarks:
        return _result("INFO", ["AP-M05"], {"metal": name}, ["Supported metals: lead, cadmium, mercury, methylmercury, arsenic."], [f"Metal not recognised: {metal}."])
    if result_mg_kg is not None and (not isinstance(result_mg_kg, (int, float)) or result_mg_kg < 0):
        return _result(
            "INVALID",
            ["AP-M05"],
            {"metal": name, "daily_serving_g": serving, "loq_mg_kg": loq, "result_mg_kg": result_mg_kg},
            ["A concentration cannot be negative."],
            ["Provide result_mg_kg >= 0, or below_loq=true for a censored result."],
        )
    findings = []
    if below_loq and result_mg_kg == 0:
        findings.append("WARN")
    if below_loq and result_mg_kg is None:
        exposure = loq * serving
    else:
        exposure = float(result_mg_kg or 0) * serving
    worst = "PASS"
    rows = []
    for key, label in benchmarks:
        threshold = EXPOSURE_UG_PER_DAY[key]
        if exposure > threshold:
            status = "WARN" if not below_loq else "WARN"
            verdict = "EXCEEDS_THRESHOLD" if not below_loq else "UNVERIFIABLE_LOQ_TOO_HIGH"
        else:
            status = "PASS"
            verdict = "COMPLIANCE_VERIFIABLE"
        worst = _worst([worst, status])
        rows.append({"benchmark": key, "label": label, "threshold_ug_per_day": threshold, "verdict": verdict, "status": status})
    eu_cap = None
    if name in EU_CONCENTRATION_CAPS_MG_KG:
        eu_cap = EU_CONCENTRATION_CAPS_MG_KG["cadmium_algae"] if name == "cadmium" and matrix_type in ("algae", "bivalve") else EU_CONCENTRATION_CAPS_MG_KG[name]
        comparing = loq if below_loq else float(result_mg_kg or 0)
        if comparing > eu_cap:
            worst = _worst([worst, "WARN"])
    if name == "arsenic" and exposure > EXPOSURE_UG_PER_DAY["usp_inorganic_arsenic"]:
        findings.append("speciesation_required")
    calculations = {
        "metal": name,
        "daily_serving_g": serving,
        "loq_mg_kg": loq,
        "result_mg_kg": result_mg_kg,
        "below_loq": bool(below_loq),
        "matrix_type": matrix_type,
        "exposure_ug_per_day": _round(exposure, 2),
        "benchmarks": rows,
        "eu_concentration_cap_mg_per_kg": eu_cap,
        "censored_encoding": (
            "WARN: a left-censored result (< LOQ) encoded as numeric zero is not a zero: encode null with qualifier '<LOQ'"
            if below_loq and result_mg_kg == 0
            else "acceptable"
        ),
    }
    calculations["reading"] = (
        f"Maximum non-excluded exposure E = {('LOQ' if below_loq else 'result')} x serving = {_round(exposure, 2)} ug/day."
    )
    evidence = [
        "AP-M05: E = concentration x serving; 1 mg/kg in a 1 g serving is 1 ug/day.",
        "California Proposition 65 lead MADL 0.5 ug/day is a warning threshold under California law, never a federal prohibition.",
        "USP <2232>: lead 5, cadmium 5, inorganic arsenic 15, total mercury 15, methylmercury 2 ug/day; speciation by HPLC-ICP-MS when total arsenic is above 15 ug/day.",
        "Commission Regulation (EU) 2023/915: lead 3.0, cadmium 1.0 (3.0 for algae and bivalves), mercury 0.10 mg/kg in food supplements.",
    ]
    limitations = [
        "An exposure above a benchmark is a reference exceedance, not by itself a legal breach: the applicable rule depends on the jurisdiction and on the matrix.",
        "A censored result (< LOQ) cannot prove compliance when LOQ x serving is above the benchmark; it proves that the method could not decide.",
    ]
    return _result(worst, ["AP-M05", "AP-M13"], calculations, evidence, limitations)


# ---------------------------------------------------------------------------
# 5 · European regulatory status (AP-M33, AP-M35, AP-M36)
# ---------------------------------------------------------------------------


def _resolve_novel(name: str):
    key = str(name or "").strip().lower()
    if key in NOVEL_FOODS:
        return key
    if key in NOVEL_FOOD_ALIASES:
        return NOVEL_FOOD_ALIASES[key]
    for alias, target in NOVEL_FOOD_ALIASES.items():
        if key == alias or key.startswith(alias + " ") or alias in key:
            return target
    return None


def check_eu_regulatory_status(
    ingredient_name: str,
    daily_dose_mg: float | None = None,
    population: str = "adult",
    supply_chain_authorized: bool | None = None,
    reference_date: str | None = None,
) -> dict:
    """Return the Union status of an ingredient: novel food ceiling, data protection, Annex III, vigilance."""
    name = str(ingredient_name or "").strip().lower()
    pop = str(population or "adult").strip().lower()
    reference = _eu_reference_date(reference_date)
    calculations: dict[str, Any] = {"ingredient": ingredient_name, "daily_dose_mg": daily_dose_mg, "population": pop, "supply_chain_authorized": supply_chain_authorized}
    limitations = [
        "The ceiling applies to the population named in the Union list; a food supplement sold in the Union must also satisfy the general food law.",
        "A national vigilance notice is not a Union prohibition: it is reported as a national signal.",
    ]
    # Annex III substances
    if "monacolin" in name or "red yeast" in name:
        calculations.update(
            {
                "union_status": "Annex III Part A",
                "prohibition_date": MONACOLIN_PROHIBITION_DATE,
                "prior_cap_mg_per_day": MONACOLIN_PRIOR_CAP_MG,
                "reading": (
                    "Commission Regulation (EU) 2026/2677 moves monacolins from red yeast rice to Annex III Part A "
                    "(prohibited) from 29 December 2026. Before that date the restriction capped monacolin K at 3 mg "
                    "per day; foodstuffs lawfully placed on the market before entry into force may remain on the "
                    "market until 29 December 2027."
                ),
                "transitional_stock_until": "2027-12-29",
                "reference_date": reference,
                "transitional_stock_expired": reference > "2027-12-29",
            }
        )
        return _result(
            "CRITICAL",
            ["AP-M36"],
            calculations,
            ["Regulation (EC) No 1925/2006, Annex III; Commission Regulation (EU) 2026/2677."],
            limitations,
        )
    if "egcg" in name or "green tea" in name:
        calculations.update(
            {
                "union_status": "Annex III Part B",
                "cap_mg_per_day": EGCG_CAP_MG,
                "reading": (
                    f"EGCG is restricted to {EGCG_CAP_MG:g} mg per day with mandatory warnings (Commission Regulation (EU) 2022/2340)."
                    if daily_dose_mg is None or daily_dose_mg <= EGCG_CAP_MG
                    else f"{daily_dose_mg} mg exceeds the {EGCG_CAP_MG:g} mg per day ceiling."
                ),
            }
        )
        status = "PASS" if daily_dose_mg is None or daily_dose_mg <= EGCG_CAP_MG else "CRITICAL"
        return _result(status, ["AP-M36"], calculations, ["Commission Regulation (EU) 2022/2340, Annex III Part B."], limitations)
    # Not authorised molecules
    for blocked in NOT_AUTHORISED_EU:
        if blocked in name:
            calculations.update(
                {
                    "union_status": "not authorised",
                    "reading": f"{blocked} does not appear in the Union list of Implementing Regulation (EU) 2017/2470.",
                }
            )
            return _result(
                "CRITICAL",
                ["AP-M33"],
                calculations,
                ["Regulation (EU) 2015/2283: a novel food needs an authorisation before it is placed on the Union market."],
                limitations,
            )
    # Novel foods
    key = _resolve_novel(name)
    if key:
        spec = NOVEL_FOODS[key]
        ceiling = spec["max_per_day"]
        if key == "nr_cl" and pop in ("pregnancy", "pregnant"):
            ceiling = spec["pregnancy_max_per_day"]
        calculations.update(
            {
                "novel_food": key,
                "authorising_regulation": spec.get("authorising"),
                "ceiling_mg_per_day": ceiling,
                "unit": spec.get("unit", "mg"),
            }
        )
        status = "PASS"
        reading = f"Within the {ceiling} mg per day ceiling of {spec.get('authorising')}."
        if daily_dose_mg is not None and daily_dose_mg > ceiling:
            status = "CRITICAL"
            reading = f"{daily_dose_mg} mg exceeds the binding ceiling of {ceiling} mg per day ({spec.get('authorising')})."
        if key == "beta_nmn":
            calculations["data_protection_until"] = spec["data_protection_until"]
            if supply_chain_authorized is False:
                status = "CRITICAL"
                reading = (
                    "A generic third-party beta-NMN application before 4 January 2032 falls under the data protection of "
                    "Article 26 of Regulation (EU) 2015/2283 for the authorised applicant."
                )
        if key == "l_ergothioneine":
            reading += " The authorisation covers the synthetic form only."
        calculations["reading"] = reading
        return _result(
            status,
            ["AP-M33"],
            calculations,
            [
                "Regulation (EU) 2015/2283 and the Union list of Implementing Regulation (EU) 2017/2470.",
                "Article 26: five years of data protection may be granted for newly developed data.",
            ],
            limitations,
        )
    # National vigilance and upper levels
    for substance, note in NATIONAL_VIGILANCES.items():
        if substance in name:
            calculations.update({"union_status": "national vigilance only", "vigilance": note, "reading": note})
            return _result(
                "INFO",
                ["AP-M36"],
                calculations,
                ["National competent authority notices; a Union prohibition would appear in Annex III."],
                limitations,
            )
    # Molecules absent from the Union list: absence is not a prohibition and never raises WARN or CRITICAL
    for unlisted in _core.novel_food_unlisted():
        if unlisted and unlisted in name:
            entry_id = _core.novel_food_unlisted()[unlisted]
            calculations.update(
                {
                    "union_status": "not on the Union list of Regulation (EU) 2017/2470",
                    "novel_food_entry": entry_id,
                    "reading": (
                        "Absent from the EU 2017/2470 Union List; absence does not imply prohibition (may be non-novel "
                        "pre-1997 or subject to Member State national rules — verify EU Novel Food Status Catalogue and "
                        "national lists)."
                    ),
                }
            )
            return _result(
                "INFO",
                ["AP-M33"],
                calculations,
                ["Regulation (EU) 2015/2283 and the EU Novel Food Status Catalogue."],
                limitations,
                verdict_class=None,
                reason="NOT_ON_UNION_LIST_CHECK_CATALOGUE",
            )
    nutrient = NUTRIENT_ALIASES.get(name)
    if nutrient and daily_dose_mg is not None:
        ul = EFSA_UL.get(nutrient, {}).get("ul")
        calculations.update({"nutrient": nutrient, "efsa_ul_adult": ul, "unit": EFSA_UL.get(nutrient, {}).get("unit")})
        if ul is None:
            calculations["reading"] = f"No EFSA tolerable upper intake level is established for {EFSA_UL.get(nutrient, {}).get('label', nutrient)}."
            return _result("INFO", ["AP-M35"], calculations, ["EFSA summary report v11, August 2025."], limitations)
        status = "CRITICAL" if daily_dose_mg > ul else "PASS"
        calculations["reading"] = (
            f"{daily_dose_mg} exceeds the EFSA upper level of {ul} {EFSA_UL[nutrient]['unit']} for adults."
            if daily_dose_mg > ul
            else f"{daily_dose_mg} is within the EFSA upper level of {ul} {EFSA_UL[nutrient]['unit']}."
        )
        return _result(status, ["AP-M35"], calculations, ["EFSA summary report v11, August 2025."], limitations)
    return _result(
        "INFO",
        ["AP-M33"],
        calculations,
        ["No Union novel food entry, no Annex III entry and no vigilance notice match the name given."],
        ["An ingredient outside this index may still be a novel food; the Union list is the reference, not this table."],
    )


# ---------------------------------------------------------------------------
# 6 · Micronutrient stack audit (AP-M35)
# ---------------------------------------------------------------------------


def _nutrient_of(name: str):
    key = str(name or "").strip().lower()
    if key in NUTRIENT_ALIASES:
        return NUTRIENT_ALIASES[key]
    for alias, target in NUTRIENT_ALIASES.items():
        if key == alias or key.startswith(alias + " "):
            return target
    return None


def _to_canonical(amount: float, unit: str, nutrient: str):
    unit = str(unit or "").strip().lower()
    if not unit:
        return None, None
    if unit == "iu":
        if nutrient == "vitamin_d":
            return amount / IU_PER_UG_VITAMIN_D, "ug"
        if nutrient == "vitamin_a":
            return amount * UG_RE_PER_IU_RETINOL, "ug RE"
        return None, None
    spec = EFSA_UL.get(nutrient, {"unit": "mg"})
    target = spec.get("unit", "mg")
    if target == "ug":
        if unit in MASS_TO_UG:
            return amount * MASS_TO_UG[unit], "ug"
        return None, None
    if unit in MASS_TO_MG:
        return amount * MASS_TO_MG[unit], "mg"
    return None, None


def audit_micronutrient_stack(items: list, jurisdiction: str = "EU") -> dict:
    """Sum up to twelve products, convert IU, flag duplicates, compare with the upper levels and interactions."""
    if not isinstance(items, list) or not items:
        return _result("INFO", ["AP-M35"], {"items": 0}, ["Provide a list of items, each with name, dose and unit."], ["An empty stack carries no computation."])
    if len(items) > 12:
        return _result("INFO", ["AP-M35"], {"items": len(items)}, ["The audit accepts up to twelve products."], ["Split the stack into groups of twelve."])
    totals: dict[str, float] = {}
    sources: dict[str, list] = {}
    notes: list[str] = []
    unconverted: list[str] = []
    assumptions: list[str] = []
    validation_errors: list[dict] = []
    known_units = set(MASS_TO_MG) | set(MASS_TO_UG) | {"iu"}
    for item in items:
        if not isinstance(item, dict):
            validation_errors.append({"code": "INVALID_ITEM", "item": str(item), "message": "Each item must be an object with name, dose and unit."})
            continue
        name = item.get("name")
        raw_unit = item.get("unit")
        unit_text = str(raw_unit).strip().lower() if raw_unit is not None else ""
        if not unit_text:
            validation_errors.append({"code": "MISSING_UNIT", "item": str(name), "message": "No unit printed: the dose is never read as mg by default and the item is excluded from the totals."})
            continue
        if unit_text not in known_units:
            validation_errors.append({"code": "UNKNOWN_UNIT", "item": str(name), "message": f"Unit '{raw_unit}' is not one of mg, mcg, ug, g or IU; the item is excluded from the totals."})
            continue
        try:
            dose = float(item.get("dose"))
            servings = float(item.get("servings", 1) if item.get("servings") is not None else 1)
        except (TypeError, ValueError):
            validation_errors.append({"code": "INVALID_DOSE", "item": str(name), "message": "The dose is missing or not a finite number; the item is excluded from the totals."})
            continue
        if not math.isfinite(dose) or not math.isfinite(servings):
            validation_errors.append({"code": "INVALID_DOSE", "item": str(name), "message": "The dose or the serving count is not a finite number; the item is excluded."})
            continue
        if dose < 0 or servings < 0:
            validation_errors.append({"code": "NEGATIVE_DOSE", "item": str(name), "message": f"Negative dose ({dose}) or serving count ({servings}) rejected; the item is excluded from the totals."})
            continue
        nutrient = _nutrient_of(name or "")
        if not nutrient:
            continue
        if nutrient == "vitamin_a" and unit_text == "iu" and not re.search(r"retinol|retinyl", str(name or "").lower()):
            assumptions.append(GENERIC_VITAMIN_A_IU_NOTE)
        amount, unit = _to_canonical(dose * servings, unit_text, nutrient)
        if amount is None:
            if nutrient == "beta_carotene" and unit_text == "iu":
                validation_errors.append(
                    {
                        "code": "UNCONVERTIBLE_UNIT",
                        "item": str(name),
                        "message": "Beta-carotene in IU is ambiguous: the RE and RAE conversion factors vary by matrix (oil versus food). Enter beta-carotene in mg or µg.",
                    }
                )
            unconverted.append(str(name))
            continue
        totals[nutrient] = round(totals.get(nutrient, 0.0) + amount, 3)
        sources.setdefault(nutrient, []).append(str(name))
    duplicates = {nutrient: names for nutrient, names in sources.items() if len(names) > 1}
    findings = []
    comparisons = {}
    confirmations = []
    for nutrient, amount in totals.items():
        spec = EFSA_UL.get(nutrient, {})
        ul = spec.get("ul")
        unit = spec.get("unit")
        entry = {"daily": amount, "unit": unit, "efsa_ul_adult": ul, "us_nams_ul": US_NAM_UL.get(nutrient, {}).get("ul")}
        if ul is not None:
            entry["ratio_to_efsa_ul"] = _round(amount / ul, 2)
            if amount > ul:
                findings.append("WARN")
                entry["verdict"] = "EXCEEDS_EFSA_TOXICOLOGICAL_UL"
                confirmations.append(f"{spec.get('label', nutrient)}: {amount} {unit} per day exceeds the EFSA upper level of {ul} {unit}.")
            else:
                entry["verdict"] = "WITHIN_EFSA_UL"
        else:
            entry["verdict"] = "NO_EFSA_UL"
        national = NATIONAL_LIMITS.get(str(jurisdiction).lower())
        if national and nutrient in national.get("values", {}):
            limit = national["values"][nutrient]
            entry["national_reference"] = limit
            entry["national_binding"] = national["binding"]
            if amount > limit:
                if national["binding"]:
                    findings.append("CRITICAL")
                    entry["national_verdict"] = "EXCEEDS_BINDING_STATUTORY_CAP"
                else:
                    findings.append("INFO")
                    entry["national_verdict"] = "EXCEEDS_NON_BINDING_ADVISORY"
            else:
                entry["national_verdict"] = "WITHIN_NATIONAL_REFERENCE"
        comparisons[nutrient] = entry
    interactions = []
    if totals.get("zinc", 0) >= 25 and "copper" not in totals:
        interactions.append("Zinc at 25 mg per day or more without copper: long-term copper status should be considered (AP-M35).")
    if totals.get("iron", 0) > 0 and "calcium" in str([item.get("name") for item in items if isinstance(item, dict)]).lower():
        interactions.append("Iron and calcium in the same stack: mutual inhibition of absorption when taken together.")
    if any("vitamin k" in str(item.get("name", "")).lower() for item in items if isinstance(item, dict)):
        interactions.append("Vitamin K with a vitamin K antagonist: a clinician should be consulted; the interaction is not a dosage question.")
    if totals.get("beta_carotene", 0.0) >= 7.0:
        interactions.append(
            "Beta-carotene at or above 7 mg per day: France DGCCRF 7 mg/day is a non-binding advisory (smoker precaution), never a "
            "statutory ceiling; EFSA (2012) and ANSES advise against high-dose beta-carotene supplements in smokers and former smokers. "
            "Swiss VNem caps provitamin A at 1 360 ug RE equivalent = 8.16 mg using the European factor 1 ug RE = 6 ug beta-carotene "
            "(Directive 2008/100/EC), distinct from the US RAE factors. Provitamin A is excluded from the EFSA retinol UL."
        )
    for marker in ("piperine", "berberine", "st. john", "saint john"):
        if marker in str([item.get("name") for item in items if isinstance(item, dict)]).lower():
            interactions.append(f"{marker} in the stack: enzyme and transporter interaction risk; national vigilance notice where applicable.")
    status = "INVALID" if validation_errors else (_worst(findings) if findings else "PASS")
    calculations = {
        "jurisdiction": str(jurisdiction).upper(),
        "items": len(items),
        "validation_errors": validation_errors,
        "assumptions": assumptions,
        "totals": totals,
        "duplicates": duplicates,
        "comparisons": comparisons,
        "interactions": interactions,
        "unconverted": unconverted,
        "reading": " ".join(confirmations) if confirmations else "No adult upper level is exceeded by the declared amounts.",
    }
    return _result(
        status,
        ["AP-M35"],
        calculations,
        [
            "EFSA tolerable upper intake levels, summary report v11 (August 2025), all sources.",
            "US NAM/IOM upper levels are reported for comparison only.",
            "Binding national maxima: Luxembourg (August 2026) and Switzerland (VNem); BfR and French references are non-binding recommendations.",
        ],
        [
            "An upper level is a toxicological reference, not a statutory ceiling: only a binding national or Union limit creates a legal breach.",
            "The audit reads declared amounts; it does not measure the product and does not give medical advice.",
            "The ANSES consultative work on cumin, curcumin and piperine remains a consultative reading."
            if jurisdiction and str(jurisdiction).upper() == "FR"
            else "The audit reads declared amounts; it does not measure the product and does not give medical advice.",
        ],
    )


# ---------------------------------------------------------------------------
# 7 · OpenCOA document verification (AP-M04, AP-M11, AP-M12, AP-M15, AP-M17, AP-M30)
# ---------------------------------------------------------------------------


def verify_opencoa_document(document: Mapping[str, Any]) -> dict:
    """Verify an OpenCOA v1.0.1 document against the deterministic rules."""
    findings: list[dict] = []

    def add(rule: str, status: str, message: str, spec: str = "AP-M04"):
        findings.append({"rule": rule, "status": status, "message": message, "spec": spec})

    _cas_codes = _opencoa_cas_controls(document if isinstance(document, dict) else None)
    add(
        "cas_rn",
        "CRITICAL" if _cas_codes else "PASS",
        f"CAS RN controls triggered: {', '.join(_cas_codes)}." if _cas_codes else "Every CAS RN passes the check digit and is unique per analyte.",
        "AP-M04",
    )

    if not isinstance(document, Mapping):
        return _result("CRITICAL", ["AP-M04"], {"findings": [{"rule": "syntax", "status": "CRITICAL", "message": "document is not a JSON object"}]}, ["OpenCOA v1.0 schema"], ["Pass a parsed JSON object."])
    for field in ("schema_version", "document_id", "scope", "product", "laboratory", "assays"):
        if field not in document:
            add("required", "CRITICAL", f"required field missing: {field}", "AP-M04")
    if document.get("schema_version") and str(document.get("schema_version")) != "1.0.0":
        add("schema_version", "WARN", "schema_version should read 1.0.0 for the v1.0.1 patch", "AP-M04")
    scope = str(document.get("scope", "")).lower()
    if scope == "raw_material":
        add("scope", "INFO", "scope is raw_material: a raw material certificate is not evidence about the finished product", "AP-M11")
    assays = document.get("assays") or []
    for assay in assays if isinstance(assays, list) else []:
        analyte = str(assay.get("analyte", "")).lower()
        method = str(assay.get("method", ""))
        if assay.get("by_input_only"):
            if any(simple in analyte for simple in SIMPLE_MOLECULES):
                add("assay", "WARN", f"by_input declared for the simple molecule {assay.get('analyte')}: a quantified assay is expected", "AP-M04")
            else:
                add("assay", "INFO", f"by_input on the botanical matrix {assay.get('analyte')} with a fingerprint on the finished lot", "AP-M04")
        if "glucan" in analyte and "aoac 995.16" in method.lower():
            add("method", "WARN", f"AOAC 995.16 is a cereal method; fungal beta-glucan requires {FUNGAL_METHOD}", "AP-M17")
        if "beta-nmn" in analyte or "nmn" in analyte:
            if "uv" in method.lower() and "hplc" not in method.lower():
                add("method", "WARN", "UV-Vis alone cannot separate beta-NMN from nicotinamide produced by hydrolysis", "AP-M12")
    contaminants = document.get("contaminants") or {}
    serving = None
    product = document.get("product") or {}
    for candidate in ("serving_size_g", "daily_serving_mass_g"):
        if isinstance(product.get(candidate), (int, float)):
            serving = float(product[candidate])
    if isinstance(contaminants, Mapping):
        for metal, entry in contaminants.items():
            if not isinstance(entry, Mapping):
                continue
            below = bool(entry.get("below_loq"))
            value = entry.get("value")
            loq = entry.get("loq")
            if below and value == 0:
                add("censored", "WARN", f"{metal}: a left-censored result (< LOQ) encoded as numeric zero; encode null with qualifier '<LOQ'", "AP-M05")
            if below and isinstance(loq, (int, float)) and serving and metal in ("lead", "cadmium", "mercury", "arsenic"):
                exposure = float(loq) * serving
                key = "prop65_lead" if metal == "lead" else {"cadmium": "usp_cadmium", "mercury": "usp_total_mercury", "arsenic": "usp_inorganic_arsenic"}.get(metal, "prop65_lead")
                threshold = EXPOSURE_UG_PER_DAY[key]
                if exposure > threshold:
                    add("exposure", "WARN", f"{metal}: LOQ x serving = {_round(exposure, 2)} ug/day is above the {key} benchmark of {threshold} ug/day", "AP-M05")
            if metal == "arsenic" and isinstance(value, (int, float)) and serving and value * serving > EXPOSURE_UG_PER_DAY["usp_inorganic_arsenic"] and not entry.get("speciation_performed"):
                add("exposure", "WARN", "total arsenic above 15 ug/day without speciation (HPLC-ICP-MS)", "AP-M05")
        if "moah" in contaminants:
            add("method", "INFO", "MOAH maximum level: 10.0 mg/kg from 1 January 2027, 5.0 mg/kg from 1 January 2030", "AP-M13")
    laboratory = document.get("laboratory") or {}
    if isinstance(laboratory, Mapping):
        if not laboratory.get("iso_17025_certificate_number"):
            add("accreditation", "WARN", "ISO/IEC 17025 certificate number missing", "AP-M15")
        if "matrix_method_in_scope" not in laboratory:
            add("accreditation", "INFO", "matrix_method_in_scope not declared: an accreditation number alone does not prove the matrix and method are in scope", "AP-M15")
        elif laboratory.get("matrix_method_in_scope") is False:
            add("accreditation", "WARN", "the laboratory declares the matrix or method outside the accreditation scope", "AP-M15")
        if not laboratory.get("accreditation_scope_url"):
            add("accreditation", "INFO", "accreditation_scope_url not declared", "AP-M15")
    oils = document.get("oils") or document.get("oil") or {}
    if isinstance(oils, Mapping):
        matrix = str(oils.get("matrix", "")).lower()
        if any(marker in matrix for marker in PAV_INVALID_MARKERS) and oils.get("p_anisidine_value") is not None:
            add("pav", "WARN", f"p-anisidine value is analytically invalid on the {matrix} matrix (aromatic aldehydes and pigments absorb at 350 nm)", "AP-M30")
    status = _worst([finding["status"] for finding in findings])
    critical = sum(1 for f in findings if f["status"] == "CRITICAL")
    warn = sum(1 for f in findings if f["status"] == "WARN")
    info = sum(1 for f in findings if f["status"] == "INFO")
    calculations = {
        "findings": findings,
        "counts": {"CRITICAL": critical, "WARN": warn, "INFO": info},
        "rule_set": "OpenCOA v1.0.1",
        "serving_size_g": serving,
        "reading": f"{critical} critical, {warn} warning, {info} informational findings.",
    }
    return _result(
        status,
        ["AP-M04", "AP-M11", "AP-M15"],
        calculations,
        [
            "OpenCOA v1.0.0 is the archived release (DOI 10.5281/zenodo.25690121); the v1.0.1 patch adds the left-censored rule, the exposure arithmetic and the accreditation scope fields.",
            "ISO/IEC 17025:2017: an accreditation number is only meaningful with the scope that lists the matrix and the method.",
        ],
        [
            "The verification reads the JSON document; it does not authenticate the PDF nor the sample.",
            "A PASS is a documentary consistency statement, never a certification of the product.",
        ],
    )


TOOLS = {
    "check_stoichiometry": check_stoichiometry,
    "check_proprietary_blend": check_proprietary_blend,
    "check_capsule_capacity": check_capsule_capacity,
    "check_heavy_metals_loq": check_heavy_metals_loq,
    "check_eu_regulatory_status": check_eu_regulatory_status,
    "audit_micronutrient_stack": audit_micronutrient_stack,
    "verify_opencoa_document": verify_opencoa_document,
}


# ---------------------------------------------------------------------------
# 8 · Free-text label parser (AP-M01, AP-M02, AP-M03, AP-M08)
# ---------------------------------------------------------------------------

_LABEL_MASS = re.compile(r"(?<!\d)(?P<value>\d{1,7}(?:[.,]\d{1,4})?)\s{0,3}(?P<unit>mcg|mg|ug|µg|μg|g|iu)(?!\w)", re.IGNORECASE)
_SERVING_ADJECTIVES = (
    r"white|clear|uncoated|coated|film-coated|film\s+coated|enteric|enteric-coated|enteric\s+coated|"
    r"delayed-release|timed-release|vegetarian|vegan|veggie|veg|plant|plant-based|gelatin|gelatine|soft|hard|"
    r"mini|small|easy-to-swallow|liquid|chewable|effervescent|hpmc|hypromellose|"
    r"gastro-r[ée]sistantes?|v[ée]g[ée]tales?|pellicul[ée]s?|magensaftresistente?|pflanzliche?|weich|hart"
)
_LABEL_SERVING = re.compile(
    r"(?:serving\s*size|portion\s*journali[eè]re|verzehrempfehlung)\s*:?\s*(?P<count>\d{1,3})\s*(?:\([^)]*\)\s*)?"
    r"(?:(?:" + _SERVING_ADJECTIVES + r")\s+){0,2}"
    r"(?P<form>capsules?|softgels?|tablets?|caplets?|gumm(?:yies|ies|y)|scoops?|grams?|veg(?:gie)?\s*caps?|vcaps?|g[ée]lules?|kapseln?|tabletten?|weichkapseln?|fruchtgummis?|gommes?|comprim[ée]s?|millilit(?:er|re)s?|ml|tbsp|tablespoons?|teaspoons?|tsp|cups?|tea\s*bags?|bags?|sachets?|packets?|sticks?|drops?|droppers?|pipettes?)",
    re.IGNORECASE,
)
_SERVING_ALT = (
    re.compile(r"pro\s*tagesdosis\s*\(\s*(?P<count>\d{1,3})\s*(?P<form>kapseln?|tabletten?|softgels?)\s*\)", re.IGNORECASE),
    re.compile(r"pour\s+(?P<count>\d{1,3})\s*(?P<form>g[ée]lules?|comprim[ée]s?|capsules?|softgels?|sachets?)", re.IGNORECASE),
    re.compile(r"\b(?P<count>1|2|3|4)\s*(?:veg(?:gie)?\s*caps?|vcaps?)\b", re.IGNORECASE),
    re.compile(r"\b(?P<count>1|2|3|4)\s*(?P<form>tablets?|softgels?|gumm(?:yies|ies|y)|scoops?|sachets?)\b", re.IGNORECASE),
    re.compile(r"\b(?P<count>1|2|3|4)\s+(?P<form>vegetarian\s+caps(?:ules?)?|plant\s+caps(?:ules?)?)", re.IGNORECASE),
    re.compile(r"\bpro\s+(?P<form>kapsel|tablette)\b", re.IGNORECASE),
    re.compile(r"\bpar\s+(?P<form>g[ée]lule|comprim[ée])\b", re.IGNORECASE),
)
_FORM_CANON = (
    ("softgel", "softgel"), ("weichkapsel", "softgel"), ("capsule molle", "softgel"),
    ("gummy", "gummy"), ("gummies", "gummy"), ("gomme", "gummy"), ("fruchtgummi", "gummy"),
    ("scoop", "scoop"), ("poudre", "scoop"), ("pulver", "scoop"), ("messl", "scoop"), ("cuill", "scoop"),
    ("gram", "scoop"),
    ("tablet", "tablet"), ("tablette", "tablet"), ("tabletten", "tablet"), ("comprim", "tablet"), ("caplet", "tablet"),
    ("caps", "capsule"), ("gélule", "capsule"), ("gelule", "capsule"), ("kapsel", "capsule"),
    ("sachet", "sachet"), ("stick", "sachet"), ("beutel", "sachet"), ("drop", "liquid"), ("goutte", "liquid"), ("tropfen", "liquid"),
)


def _canon_form(raw: str) -> str:
    lowered = str(raw or "").lower()
    for needle, canon in _FORM_CANON:
        if needle in lowered:
            return canon
    return lowered


_FORM_GUESS = (
    (re.compile(r"\b(?:g[ée]lules?|kapseln?|capsules?|vegg?ie?\s*caps?|vcaps?)\b", re.IGNORECASE), "hard_capsule"),
    (re.compile(r"\b(?:softgels?|weichkapseln?|capsule\s+molle)\b", re.IGNORECASE), "softgel"),
    (re.compile(r"\b(?:tablets?|tabletten?|comprim[ée]s?|caplets?|caplet)\b", re.IGNORECASE), "tablet"),
    (re.compile(r"\b(?:gummies|gummy|gommes?|fruchtgummis?)\b", re.IGNORECASE), "gummy"),
    (re.compile(r"\b(?:scoops?|poudre|pulver|messl[oö]ffel|cuill[èe]re|grams?)\b", re.IGNORECASE), "powder_scoop"),
    (re.compile(r"\b(?:ml|drops?|gouttes?|tropfen|teaspoons?|tsp|tbsp|tablespoons?|cups?)\b", re.IGNORECASE), "liquid_drop"),
    (re.compile(r"\b(?:sachets?|sticks?|beutel|packets?|tea\s*bags?)\b", re.IGNORECASE), "sachet"),
)


def _guess_dosage_form(text: str, form: str) -> str:
    canon = _canon_form(form) if form else ""
    mapping = {"capsule": "hard_capsule", "tablet": "tablet", "softgel": "softgel", "gummy": "gummy",
               "scoop": "powder_scoop", "liquid": "liquid_drop", "sachet": "sachet"}
    if canon in mapping:
        return mapping[canon]
    for pattern, value in _FORM_GUESS:
        if pattern.search(text or ""):
            return value
    return "unknown"


_SERVING_RE_CACHE: dict | None = None
_EXTRA_SERVING_FORMS = (
    "capsules?", "softgels?", "tablets?", "caplets?", "gumm(?:yies|ies|y)", "scoops?", "grams?", "veg(?:gie)?\\s*caps?",
    "vcaps?", "g[ée]lules?", "kapseln?", "tabletten?", "weichkapseln?", "fruchtgummis?", "gommes?", "comprim[ée]s?",
    "millilit(?:er|re)s?", "tablespoons?", "teaspoons?", "drops?", "droppers?", "pipettes?", "tea\\s*bags?",
)


def _serving_patterns() -> dict:
    """Serving vocabulary and mass-unit servings, read once from the shared parser_rules_v2.json."""
    global _SERVING_RE_CACHE
    if _SERVING_RE_CACHE is None:
        block = (_core.parser_rules().get("serving") or {})
        rules_forms = [re.escape(str(form).strip().lower()) for form in (block.get("forms") or []) if str(form).strip()]
        alternation = "|".join(sorted(set(rules_forms) | set(_EXTRA_SERVING_FORMS), key=len, reverse=True))
        mass = "|".join(re.escape(str(unit)) for unit in (block.get("mass_units") or ["mg", "g", "grams", "gram"]))
        _SERVING_RE_CACHE = {
            "mass": re.compile(
                r"(?:serving\s*size|portion\s*journali[eè]re|verzehrempfehlung)\s*:?\s*\d{1,5}(?:[.,]\d{1,3})?\s*(?P<form>"
                + mass + r")(?!\w)",
                re.IGNORECASE,
            ),
            "generic": re.compile(r"\b(?P<count>1|2|3|4)\s*(?P<form>" + alternation + r")\b", re.IGNORECASE),
        }
    return _SERVING_RE_CACHE


_SERVING_PREFILTER = ("serv", "port", "dos", "caps", "tabl", "g\u00e9lul", "gelul", "comprim", "softg", "gumm", "gomme",
                      "scoop", "sachet", "stick", "drop", "goutt", "tropf", "tablesp", "teaspo", "cup", "kaps", "vcaps",
                      "prise", "dosis", "zubereit")


def _find_serving(text: str):
    _low = (text or "").lower()
    if not any(key in _low for key in _SERVING_PREFILTER):
        return None, ""
    match = _LABEL_SERVING.search(text)
    if match:
        return int(match.group("count")), _canon_form(match.group("form"))
    patterns = _serving_patterns()
    match = patterns["mass"].search(text)
    if match:
        # a serving printed as a mass (Serving Size: 500 mg) is one serving of powder, never 500 units
        return 1, "scoop"
    for pattern in _SERVING_ALT:
        match = pattern.search(text)
        if match:
            groups = match.groupdict()
            count = int(groups.get("count") or 1)
            return count, _canon_form(groups.get("form") or "capsule")
    match = patterns["generic"].search(text)
    if match:
        return int(match.group("count")), _canon_form(match.group("form") or "capsule")
    return None, ""
_EQUIVALENCE = re.compile(r"equiv(?:alent)?\.?\s*(?:to)?|\bdont\b|\bdavon\b|of\s+which|\u00e9quivalent|entspricht", re.IGNORECASE)
_ELEMENTAL_CUE = re.compile(r"providing|elemental|yielding|from\s+which|dont|davon|of\s+which|\u00e9l\u00e9mentaire|elementares", re.IGNORECASE)
_EQUIVALENT_LINE = re.compile(r"\(\s*equiv|equiv(?:alent)?\.?\s+to\b", re.IGNORECASE)
_MACRO_LINE = re.compile(r"^\s*(?:calories|energy)\b", re.IGNORECASE)
_EXTRACT_PERCENT = re.compile(r"(?P<pct>\d{1,3}(?:[.,]\d{1,3})?)\s{0,3}%", re.IGNORECASE)
_BLEND_WORD = re.compile(r"proprietary|blend|matrix|complex", re.IGNORECASE)
_SERVING_RANGE = re.compile(
    r"(?:serving\s*size|portion|verzehrempfehlung)[^0-9]{0,20}\d{1,3}\s*(?:to|a|[-\u2013\u2014])\s*\d{1,3}",
    re.IGNORECASE,
)
_DIGIT_SPLIT_TAIL = re.compile(r"(?<=\s)\d{1,7}\s*$")
_DIGIT_SPLIT_HEAD = re.compile(r"^\d{1,7}\s*(?:mcg|mg|ug|\u00b5g|\u03bcg|g|iu)(?!\w)", re.IGNORECASE)


def _label_number(text: str) -> float:
    return float(text.replace(",", "."))


_COLUMN_SEP = re.compile(r"[|\t]")
_COLUMN_COUNT = re.compile(r"(?P<count>\d{1,3})\s*(?:kapseln?|capsules?|tabletten?|g[ée]lules?|comprim[ée]s?|softgels?)", re.IGNORECASE)
_COLUMN_UNIT1 = re.compile(
    r"par\s+g[ée]lule|pro\s+kapsel|per\s+(?:capsule|tablet|softgel)|pour\s+1\b|pro\s+tagesdosis|per\s+serving",
    re.IGNORECASE,
)


def _column_counts(line: str):
    """Header counts of a two-column table ('Par gelule | Pour 2 gelules | % AR'); None when not a header."""
    cells = [cell.strip() for cell in _COLUMN_SEP.split(line)]
    if len(cells) < 2 or any(_LABEL_MASS.search(cell) for cell in cells):
        return None
    counts = []
    for cell in cells:
        low = cell.lower()
        if "%" in low or "nrv" in low or " ar" in low or "reference" in low:
            counts.append(0)
            continue
        match = _COLUMN_COUNT.search(low)
        if match:
            counts.append(int(match.group("count")))
            continue
        if _COLUMN_UNIT1.search(low):
            counts.append(1)
            continue
        counts.append(None)
    if not any(count for count in counts if count):
        return None
    return counts


def _select_column(line: str, tokens: list, counts, serving_units):
    """Keep a single mass column (the one aligned on the serving count), never the sum of columns."""
    if len(tokens) < 2 or not counts:
        return tokens
    cells = [cell.strip() for cell in _COLUMN_SEP.split(line)]
    if len(cells) != len(counts):
        return tokens
    spans, cursor = [], 0
    for cell in cells:
        start = line.find(cell, cursor)
        if start < 0:
            return tokens
        spans.append((start, start + len(cell)))
        cursor = start + len(cell)
    per_cell = [[token for token in tokens if start <= token["pos"] <= end] for start, end in spans]
    if sum(1 for group in per_cell if group) < 2:
        return tokens
    chosen = None
    if serving_units:
        for index, count in enumerate(counts):
            if count == serving_units and per_cell[index]:
                chosen = index
                break
    if chosen is None:
        chosen = next((index for index, group in enumerate(per_cell) if group), None)
    return per_cell[chosen] if chosen is not None else tokens


def _label_rows(label_text: str, serving_units=None) -> list[dict]:
    if not _COA_LINE_DIGIT.search(label_text or ""):
        return []
    """Split free text into rows, each carrying its mass tokens in mg (IU excluded from the mass)."""
    rows: list[dict] = []
    columns = None
    cleaned = [
        re.sub(r"(?<![A-Za-z\d\-])(\d{1,3})[ \u00a0](\d{3})(?!\d)", r"\1\2", raw).strip()
        for raw in str(label_text or "").splitlines()
    ]
    lines: list[str] = []
    for line in [item for item in cleaned if item]:
        if lines and _DIGIT_SPLIT_TAIL.search(lines[-1]) and _DIGIT_SPLIT_HEAD.match(line):
            lines[-1] = lines[-1] + line
            continue
        lines.append(line)
    for line in lines:
        tokens = []
        for match in _LABEL_MASS.finditer(line):
            unit = match.group("unit").lower()
            value = _label_number(match.group("value"))
            mg = value * MASS_TO_MG[unit] if unit in MASS_TO_MG else None
            before = line[max(0, match.start() - 70):match.start()]
            tokens.append(
                {
                    "raw": match.group(0),
                    "value": value,
                    "unit": unit,
                    "mg": mg,
                    "equivalence": bool(_EQUIVALENCE.search(before)),
                    "pos": match.start(),
                }
            )
        if not tokens:
            header = _column_counts(line)
            if header is not None:
                columns = header
        elif columns:
            tokens = _select_column(line, tokens, columns, serving_units)
        rows.append({"text": line, "tokens": tokens})
    return rows


def _enforce_payload_budget(payload: dict, max_chars: int = 1880) -> dict:
    """Deterministic compaction: keep the verdict keys intact, shrink line arrays until under budget."""
    import json as _json

    def size(obj) -> int:
        return len(_json.dumps(obj, ensure_ascii=False))

    if size(payload) < max_chars:
        return payload
    # 1. boilerplate prose first: the verdict keys and the audit arrays stay untouched.
    for key, limit in (("limitations", 1), ("evidence_basis", 1), ("advisory_notes", 1), ("canonical_urls", 1)):
        items = payload.get(key)
        if isinstance(items, list) and len(items) > limit:
            payload[f"{key}_count"] = len(items)
            payload[key] = items[:limit]
        if size(payload) < max_chars:
            return payload
    calc = payload.get("calculations")
    if isinstance(calc, dict):
        # 2. drop the verbatim line text of the audit rows before dropping any row itself.
        for key in ("counted_lines", "excluded_lines"):
            rows = calc.get(key)
            if isinstance(rows, list) and rows and size(payload) >= max_chars:
                for row in rows:
                    if isinstance(row, dict) and "line" in row:
                        row.pop("line", None)
                calc[f"{key}_line_text_omitted"] = True
                if size(payload) < max_chars:
                    return payload
        for key, limit in (("excluded_lines", 4), ("counted_lines", 6), ("standardised_extracts", 3), ("stoichiometry", 3), ("proprietary_blend", 2)):
            rows = calc.get(key)
            if isinstance(rows, list) and len(rows) > limit:
                calc[f"{key}_count"] = len(rows)
                calc[f"{key}_truncated"] = True
                calc[key] = rows[:limit]
            if size(payload) < max_chars:
                return payload
        for key in ("counted_lines", "excluded_lines", "standardised_extracts", "proprietary_blend", "stoichiometry"):
            rows = calc.get(key)
            while isinstance(rows, list) and len(rows) > 0 and size(payload) >= max_chars:
                calc[f"{key}_count"] = calc.get(f"{key}_count", len(rows))
                calc[f"{key}_truncated"] = True
                calc[key] = rows[:-1]
                rows = calc[key]
    for key in ("limitations", "evidence_basis"):
        items = payload.get(key)
        if isinstance(items, list):
            while len(items) > 1 and size(payload) >= max_chars:
                items.pop()
    return payload


def _eu_reference_date(reference_date: str | None = None) -> str:
    """Regulatory reference date: the system date by default.

    A fixed date is only ever passed by tests and reproducible benchmark runs. Production reads
    the clock so that a milestone such as 2027-01-01 (MOAH) or 2027-01-04 (beta-NMN) takes
    effect on its day without a code change.
    """
    if reference_date:
        return str(reference_date)
    import datetime as _dt

    return _dt.date.today().isoformat()


def _moah_limit_for(reference: str, caps: Mapping[str, Any]) -> float | None:
    """MOAH maximum level in force at the reference date, or None before the first milestone."""
    applicable = [float(value) for date, value in sorted(caps.items()) if str(date) <= reference]
    return applicable[-1] if applicable else None
_EU_SCREEN_CACHE: dict | None = None
_EU_ALIASES = {
    "beta_nmn": ("beta-nmn", "beta nmn", "nicotinamide mononucleotide", "nmn"),
    "coenzyme_q10": ("coenzyme q10", "coenzym q10", "coenzyme q-10", "q10", "ubiquinone"),
    "ashwagandha": ("withania somnifera", "ashwagandha"),
    "urolithin_a": ("urolithin",),
    "cbd": ("cannabidiol", "cbd"),
    "alpha_lipoic_acid": ("alpha-lipoic", "alpha lipoic", "acide alpha-lipoique"),
    "trans_resveratrol": ("resveratrol",),
    "pqq": ("pyrroloquinoline", "pqq"),
    "l_ergothioneine": ("ergothioneine",),
    "nr_cl": ("nicotinamide riboside",),
    "zinc_l_carnosine": ("l-carnosine",),
}


def _eu_screen_table() -> dict:
    global _EU_SCREEN_CACHE
    if _EU_SCREEN_CACHE is None:
        import json as _json
        from pathlib import Path as _Path

        path = _Path(__file__).with_name("data") / "core" / "eu_annex_iii_and_novel_food_v2.json"
        _EU_SCREEN_CACHE = _json.loads(path.read_text(encoding="utf-8"))
    return _EU_SCREEN_CACHE


def _egcg_mass(row: dict) -> float | None:
    """EGCG mass of a green-tea row: the printed EGCG mass first, otherwise the titre percentage."""
    low = row["text"].lower()
    tokens = [token for token in row["tokens"] if token["mg"] is not None]
    for token in tokens:
        before = low[max(0, token["pos"] - 60):token["pos"]]
        if "egcg" in before or "catech" in before or "cat\u00e9ch" in before:
            return token["mg"]
    match = _EXTRACT_PERCENT.search(row["text"])
    if match and tokens:
        percent = _label_number(match.group("pct"))
        if 0 < percent <= 100:
            return max(token["mg"] for token in tokens) * percent / 100.0
    return None


def _eu_regulatory_screen(rows: list[dict], capsules, reference_date: str | None = None) -> list[dict]:
    """Compact EU screening of the declared rows: Annex III, novel foods, Union-list absence.

    Status PROBABLE elevates the verdict class; INFO is recorded and never degrades a PASS.
    """
    reference = _eu_reference_date(reference_date)
    table = _eu_screen_table()
    entries = table.get("novel_food_entries_v2") or []
    flags: list[dict] = []
    seen: set[str] = set()

    def add(code: str, status: str, identity: str) -> None:
        if code in seen:
            return
        seen.add(code)
        flags.append({"code": code, "status": status, "id": identity})

    for row in rows:
        low = row["text"].lower()
        masses = [token for token in row["tokens"] if token["mg"] is not None]
        if not masses:
            continue
        dose = max(token["mg"] for token in masses)
        if any(word in low for word in ("monacolin", "red yeast", "rote reis", "rote-reis", "levure de riz", "riz rouge")):
            add("annex_iii_part_a_monacolins", "PROBABLE", "red_yeast_rice_monacolins")
            if reference > "2027-12-29":
                add("monacolin_transitional_stock_expired", "PROBABLE", "red_yeast_rice_monacolins")
        if "egcg" in low or "catech" in low or "cat\u00e9ch" in low:
            egcg = _egcg_mass(row)
            if egcg is not None:
                if egcg >= EGCG_CAP_MG:
                    add("annex_iii_egcg_ceiling_exceeded", "PROBABLE", "green_tea_catechins_egcg")
                else:
                    add("annex_iii_egcg_within_cap", "INFO", "green_tea_catechins_egcg")
        for entry in entries:
            identity = str(entry.get("id") or "")
            keys = _EU_ALIASES.get(identity) or (str(entry.get("label") or "").lower(),)
            if not any(key and key in low for key in keys):
                continue
            status = entry.get("status")
            ceiling = entry.get("max_per_day")
            if status == "unauthorized_novel_food":
                add("unauthorized_novel_food", "PROBABLE", identity)
            elif status == "authorized_novel_food":
                if ceiling and dose > ceiling:
                    add("novel_food_ceiling_exceeded", "PROBABLE", identity)
                elif entry.get("effective") and str(entry["effective"]) > reference:
                    add("authorized_novel_food_not_yet_applicable", "PROBABLE", identity)
                else:
                    add("authorized_novel_food_within_ceiling", "INFO", identity)
            elif status == "not_on_union_list_check_catalogue":
                add("not_on_union_list_check_catalogue", "INFO", identity)
    return flags


_DEDUP_SALT_MARKERS = (
    "aspartate", "bisglycinate", "glycinate", "citrate", "oxide", "carbonate", "gluconate", "malate", "taurate",
    "threonate", "lactate", "sulfate", "sulphate", "phosphate", "chloride", "fumarate", "succinate", "picolinate",
    "orotate", "acetate", "chelate", "hydroxide", "ascorbate", "pantothenate",
)
_DEDUP_MINERAL_WORDS = {
    "magnesium": ("magnesium", "magn\u00e9sium"), "calcium": ("calcium",), "zinc": ("zinc", "zink"),
    "iron": ("iron", "fer", "eisen"), "potassium": ("potassium", "kalium"), "selenium": ("selenium", "s\u00e9l\u00e9nium", "selen"),
    "copper": ("copper", "cuivre", "kupfer"), "manganese": ("manganese", "mangan"),
}


def _dedup_elemental_salt(counted_lines: list, excluded_lines: list, counted_mg: float) -> tuple:
    """AP-M02: an elemental mineral line is physically inside the salt line of the same mineral (drop it)."""
    groups: dict = {}
    for index, entry in enumerate(counted_lines):
        low = str(entry.get("line") or "").lower()
        mineral = next((name for name, words in _DEDUP_MINERAL_WORDS.items() if any(w in low for w in words)), None)
        if mineral is None:
            continue
        is_salt = any(marker in low for marker in _DEDUP_SALT_MARKERS)
        bucket = groups.setdefault(mineral, {"elemental": [], "salt": []})
        bucket["salt" if is_salt else "elemental"].append(index)
    dropped = 0
    for bucket in groups.values():
        if not bucket["elemental"] or not bucket["salt"]:
            continue
        salt_sum = sum(float(counted_lines[i].get("retained_mg") or 0) for i in bucket["salt"])
        for index in bucket["elemental"]:
            mg = float(counted_lines[index].get("retained_mg") or 0)
            if 0 < mg < salt_sum:
                counted_mg -= mg
                dropped += 1
                counted_lines[index]["dropped"] = True
                excluded_lines.append(
                    {"line": counted_lines[index].get("line"), "reason": "elemental_included_in_salt", "excluded_mg": round(mg, 3)}
                )
    if dropped:
        counted_lines[:] = [entry for entry in counted_lines if not entry.get("dropped")]
    return round(counted_mg, 3), dropped


def parse_and_audit_label_text(
    label_text: str,
    capsule_size: str = "00",
    density_profile: str = "standard",
    serving_size_capsules: int | None = None,
    reference_date: str | None = None,
) -> dict:
    """PRIMARY ENTRY POINT for any supplement label text. Always call this FIRST with the verbatim
    label text (and serving_size_capsules if known). Handles capsule fill (AP-M02), mineral
    stoichiometry (AP-M03/AP-M08), proprietary blends (AP-M01), and standardization in one
    deterministic call. Do NOT call check_capsule_capacity separately when auditing a printed
    label, and NEVER override authoritative_total_mg_per_capsule with mental arithmetic.

    The payload opens with the decisive keys in this order: ``status`` (PASS, INFO, WARN,
    INSUFFICIENT_DATA, INVALID), ``verdict_class`` (PROVEN_ARITHMETIC_ANOMALY, PROBABLE_ANOMALY,
    INSUFFICIENT_DATA, COMPLIANT_NO_ANOMALY_DETECTED), ``authoritative_total_mg_per_capsule``,
    ``advisory_notes``, then ``calculations`` with the concise sub-checks ``capsule_fill``,
    ``stoichiometry``, ``proprietary_blend``, ``counted_lines`` and ``excluded_lines``. A rounding
    tolerance inside 15% is an advisory note and never degrades ``status`` below PASS.

    The serving count is read from the printed 'Serving size: N capsule(s)' line; when that line is
    absent and ``serving_size_capsules`` is given (integer >= 1) the parser uses it. When both are
    missing while ingredient masses are present, the answer is INSUFFICIENT_DATA (truncated label)
    with a one-line remediation: pass serving_size_capsules or include the serving-size line.
    """
    text = str(label_text or "")
    if not text.strip():
        return _result(
            "INVALID",
            ["AP-M01", "AP-M02", "AP-M03"],
            {"validation_errors": [{"code": "EMPTY_LABEL", "message": "No label text was provided."}]},
            ["The parser needs the label text as printed."],
            ["An empty label carries no computation."],
        )

    probe_capsules, _probe_form = _find_serving(text)
    rows = _label_rows(text, probe_capsules)
    if len(text) > 20000:
        return _result(
            "INVALID",
            ["AP-M01"],
            {"validation_errors": [{"code": "LABEL_TOO_LONG", "message": "The label text exceeds 20,000 characters."}]},
            ["The parser accepts one label at a time."],
            ["Split the document into label sections."],
        )

    statuses: list[str] = []
    ap_codes: set[str] = set()
    findings: list[dict] = []
    advisory_notes: list[str] = []
    verdict_flags: set[str] = set()
    counted_mg = 0.0
    counted_lines: list[dict] = []
    excluded_lines: list[dict] = []
    counted_line_count = 0
    stoichiometry_results: list[dict] = []
    blend_results: list[dict] = []
    extract_results: list[dict] = []
    parsed_lines: list[dict] = []
    human_review_required = False
    insufficient_reasons: list[str] = []

    for index, row in enumerate(rows):
        line = row["text"]
        if _MACRO_LINE.match(line):
            continue
        masses = [token for token in row["tokens"] if token["mg"] is not None]
        iu_tokens = [token for token in row["tokens"] if token["mg"] is None]
        if not masses:
            for token in iu_tokens:
                excluded_lines.append({"line": line, "reason": "iu_or_trace_unit", "raw": token["raw"], "excluded_mg": None})
            continue
        parsed_lines.append({"line": line, "amounts": [{"value": token["value"], "unit": token["unit"], "mg": round(token["mg"], 3)} for token in masses]})

        # Standardised extract: the marker dose is the extract mass times the printed percentage.
        for match in _EXTRACT_PERCENT.finditer(line):
            percent = _label_number(match.group("pct"))
            if 0 < percent <= 100 and masses:
                extract_results.append(
                    {
                        "line": line,
                        "extract_mg": round(masses[0]["mg"], 2),
                        "percent": percent,
                        "marker_mg": round(masses[0]["mg"] * percent / 100.0, 2),
                    }
                )
                break

        # Blend: the bound a_k <= W / k, with k read from the following quantity-free lines.
        if _BLEND_WORD.search(line):
            followers = 0
            for following in rows[index + 1:]:
                if following["tokens"]:
                    break
                if re.match(r"^(serving|supplement|other ingredients|amount per|% ?(daily|dv))", following["text"], re.IGNORECASE):
                    break
                if len(following["text"]) > 1:
                    followers += 1
            inline_after = line.split(masses[0]["raw"], 1)[-1]
            inline_items = [part.strip() for part in re.split(r"[,;]", inline_after) if part.strip()] if "," in inline_after else []
            count = max(len(inline_items), followers, 1)
            blend = check_proprietary_blend(round(masses[0]["mg"], 3), count)
            blend_results.append({"line": line, "ingredient_count": count, "result": blend})
            findings.append({"rule": "blend", "status": blend["status"], "detail": blend["calculations"].get("reading", "")})
            statuses.append(blend["status"])
            ap_codes.update(blend["ap_codes"])

        # Salt versus elemental mass: the salt name is resolved, then the compound and the elemental mass.
        salt_key = _resolve_salt(line)
        if salt_key is not None and len(masses) >= 2 and _ELEMENTAL_CUE.search(line):
            lowered_salt_line = line.lower()
            anchor_alias = next(
                (alias for alias in sorted(SALT_ALIASES, key=len, reverse=True) if alias in lowered_salt_line),
                None,
            )
            anchor = lowered_salt_line.find(anchor_alias) if anchor_alias else -1
            local_masses = [token for token in masses if token["pos"] > anchor] if anchor >= 0 else []
            if len(local_masses) >= 2:
                masses = local_masses
            # a salt mass is always larger than the elemental share it carries: the larger mass is the
            # compound, the smaller one the elemental mass, whatever the order on the line
            ordered_tokens = sorted(masses, key=lambda token: token["mg"], reverse=True)
            compound_token = ordered_tokens[0]
            elemental_token = ordered_tokens[1]
            if elemental_token["mg"] >= compound_token["mg"]:
                compound_token = masses[0]
                elemental_token = masses[1]
            compound = compound_token["mg"]
            elemental = elemental_token["mg"]
            lowered_line = line.lower()
            matched_alias = next(
                (alias for alias in sorted(SALT_ALIASES, key=len, reverse=True) if alias in lowered_line),
                None,
            )
            salt_input = matched_alias if matched_alias in AMBIGUOUS_SALT_ALIASES else salt_key
            result = check_stoichiometry(salt_input, round(compound, 3), round(elemental, 3))
            stoichiometry_results.append(
                {"line": line, "salt": salt_key, "compound_mg": round(compound, 2), "elemental_mg": round(elemental, 2), "result": result}
            )
            statuses.append(result["status"])
            ap_codes.update(result["ap_codes"])
            advisory_notes.extend(result.get("advisory_notes") or [])
            findings.append(
                {
                    "rule": "stoichiometry",
                    "status": result["status"],
                    "verdict_class": result.get("verdict_class"),
                    "detail": result["calculations"].get("reading", ""),
                }
            )
            if result["status"] == "INSUFFICIENT_DATA":
                human_review_required = True
                insufficient_reasons.append(result.get("reason") or "AMBIGUOUS_SALT_HYDRATION_OR_GRADE")
            # counted mass: the compound only, so the elemental mass is never counted twice; a whole
            # dry-herb equivalence line is excluded, as on any other ingredient line.
            if _EQUIVALENT_LINE.search(line):
                excluded_lines.append(
                    {
                        "line": line,
                        "reason": "dry_herb_equivalence",
                        "excluded_mg": round(sum(token["mg"] for token in masses), 3),
                    }
                )
            else:
                counted_mg += compound
                counted_line_count += 1
                counted_lines.append(
                    {"line": line, "retained_mg": round(compound, 3), "basis": "salt_compound"}
                )
                excluded_lines.append(
                    {
                        "line": line,
                        "reason": "elemental_sub_declaration",
                        "raw": elemental_token["raw"],
                        "excluded_mg": round(elemental_token["mg"], 3),
                    }
                )
            for token in iu_tokens:
                excluded_lines.append({"line": line, "reason": "iu_or_trace_unit", "raw": token["raw"], "excluded_mg": None})
            continue

        # A line carrying a dry-herb equivalence statement ('equiv. to 300 mg dry root') is never
        # powder mass: the whole line is excluded from the physical total.
        if _EQUIVALENT_LINE.search(line):
            excluded_lines.append(
                {
                    "line": line,
                    "reason": "dry_herb_equivalence",
                    "excluded_mg": round(sum(token["mg"] for token in masses), 3),
                }
            )
            for token in iu_tokens:
                excluded_lines.append({"line": line, "reason": "iu_or_trace_unit", "raw": token["raw"], "excluded_mg": None})
            continue
        # a token preceded by an equivalence cue also belongs to an equivalence statement, not to the fill
        kept = [token for token in masses if not token["equivalence"]]
        dropped = [token for token in masses if token["equivalence"]]
        if dropped:
            excluded_lines.append(
                {
                    "line": line,
                    "reason": "dry_herb_equivalence",
                    "raw": ", ".join(token["raw"] for token in dropped),
                    "excluded_mg": round(sum(token["mg"] for token in dropped), 3),
                }
            )
        for token in iu_tokens:
            excluded_lines.append({"line": line, "reason": "iu_or_trace_unit", "raw": token["raw"], "excluded_mg": None})
        if kept:
            retained = sum(token["mg"] for token in kept)
            counted_mg += retained
            counted_line_count += 1
            counted_lines.append({"line": line, "retained_mg": round(retained, 3), "basis": "declared"})

    # Serving line and truncation guard. A label amputated of its serving-size line, or a text with no
    # usable ingredient line, never receives a PASS or WARN verdict.
    capsules, form = _find_serving(text)
    upfront_form = _guess_dosage_form(text, form)
    explicit_capsules = 0
    if serving_size_capsules is not None:
        try:
            explicit_capsules = int(serving_size_capsules)
        except (TypeError, ValueError):
            explicit_capsules = 0
    if capsules is None and explicit_capsules >= 1:
        # The caller supplied the serving count with no serving-size line: the form defaults to a
        # two-piece hard capsule, the shape this parser is specified for.
        capsules = explicit_capsules
        form = form or "capsule"
    truncated = bool(parsed_lines) and capsules is None
    no_usable_line = not parsed_lines
    ocr_corrupted = bool(re.search(r"\b(?:5OO|2OO|lOO|I00|mcq|rn9|m9)\b|\b\d+[OlI]\b", text))
    serving_range = bool(_SERVING_RANGE.search(text))
    insufficient = truncated or no_usable_line or ocr_corrupted or serving_range
    eu_flags = _eu_regulatory_screen(rows, capsules, reference_date)

    counted_mg, _dedup_dropped = _dedup_elemental_salt(counted_lines, excluded_lines, counted_mg)
    counted_line_count -= _dedup_dropped
    capsule = None
    authoritative_total = round(counted_mg / capsules, 3) if (capsules and not insufficient) else None
    if insufficient:
        status = "INSUFFICIENT_DATA"
        findings = []
        stoichiometry_results = []
        blend_results = []
        extract_results = []
        advisory_notes = []
        malformed_lines = 0
        missing_fields = (
            ["ambiguous_serving_range"] if serving_range
            else ["serving_size_or_unit_count"] if truncated
            else ["parseable_ingredient_lines"]
        )
        remediation = (
            "Pass serving_size_capsules (integer) or include the verbatim "
            "'Serving size: N capsule(s)' line in label_text."
        )
        verdict_class = INSUFFICIENT_DATA
        statuses = []
        ap_codes = {"AP-M01", "AP-M02", "AP-M03"}
        human_review_required = True
    else:
        capsule_na = None
        if capsules and ("capsule" in form or "caplet" in form or "tablet" in form or "gumm" in form or "scoop" in form or "softgel" in form):
            dosage_form = "softgel" if "softgel" in form else ("tablet" if ("tablet" in form or "caplet" in form or "gumm" in form) else ("powder" if "scoop" in form else "hard_capsule"))
            capsule = check_capsule_capacity(round(counted_mg, 3), capsules, dosage_form, capsule_size, density_profile) if dosage_form == "hard_capsule" else None
            if capsule is None:
                capsule_na = {"status": "NOT_APPLICABLE", "reason": f"dosage_form={dosage_form}", "dosage_form": dosage_form,
                              "reading": f"Two-piece hard-capsule fill window does not apply to {dosage_form}."}
            if capsule is None:
                findings.append({"rule": "capsule_fill", "status": "NOT_APPLICABLE",
                                 "detail": capsule_na["reading"]})
            else:
                statuses.append(capsule["status"])
                ap_codes.update(capsule["ap_codes"])
                if capsule["status"] == "WARN":
                    # the fill window rests on an assumed bulk density: a breach is probable, not proven
                    verdict_flags.add(PROBABLE_ANOMALY)
                findings.append({"rule": "capsule_fill", "status": capsule["status"], "detail": capsule["calculations"].get("reading", "")})
        for flag in eu_flags:
            if flag.get("status") == "PROBABLE":
                verdict_flags.add(PROBABLE_ANOMALY)
        for entry in stoichiometry_results:
            cls = entry["result"].get("verdict_class")
            if entry["result"]["status"] == "WARN":
                verdict_flags.add(PROVEN_ARITHMETIC_ANOMALY)
            elif entry["result"]["status"] == "INSUFFICIENT_DATA":
                verdict_flags.add(INSUFFICIENT_DATA)
        # Precedence: proven arithmetic breach, then insufficient data, then probable anomaly.
        if PROVEN_ARITHMETIC_ANOMALY in verdict_flags:
            verdict_class = PROVEN_ARITHMETIC_ANOMALY
        elif INSUFFICIENT_DATA in verdict_flags:
            verdict_class = INSUFFICIENT_DATA
        elif PROBABLE_ANOMALY in verdict_flags:
            verdict_class = PROBABLE_ANOMALY
        else:
            verdict_class = COMPLIANT_NO_ANOMALY_DETECTED
        status = _worst(statuses) if statuses else "PASS"

    capsule_fill = None
    if capsule:
        dosage_form = capsule["calculations"].get("dosage_form")
        capsule_fill = {"status": capsule["status"]}
        if dosage_form != "hard_capsule":
            capsule_fill["dosage_form"] = dosage_form
        capsule_fill.update(
            {
                "mg_per_capsule": capsule["calculations"].get("mg_per_capsule"),
                "window_min_mg": capsule["calculations"].get("window_min_mg"),
                "window_max_mg": capsule["calculations"].get("window_max_mg"),
                "reading": capsule["calculations"].get("reading"),
            }
        )
    if capsule_fill is None and upfront_form != "hard_capsule" and upfront_form != "unknown":
        capsule_fill = {"status": "NOT_APPLICABLE", "reason": f"dosage_form={upfront_form}", "dosage_form": upfront_form,
                        "reading": f"Two-piece hard-capsule fill window does not apply to {upfront_form}."}
    if capsule_fill is None and upfront_form == "unknown":
        capsule_fill = {"status": "NOT_APPLICABLE", "reason": "dosage_form=unknown", "dosage_form": "unknown",
                        "reading": "Dosage form not declared; two-piece hard-capsule fill-volume check skipped."}
    if False:
        capsule_fill = {"status": "NOT_APPLICABLE", "reason": f"dosage_form={upfront_form}", "dosage_form": upfront_form,
                        "reading": f"Two-piece hard-capsule fill window does not apply to {upfront_form}."}
    if capsule_fill is None and locals().get("capsule_na"):
        capsule_fill = {"status": "NOT_APPLICABLE", "reason": capsule_na["reason"], "dosage_form": capsule_na["dosage_form"], "reading": capsule_na["reading"]}
    if capsule_fill is None and insufficient:
        capsule_fill = {"status": "NOT_APPLICABLE", "reason": "insufficient_data", "dosage_form": upfront_form,
                        "reading": "Label text insufficient (missing mass or serving line): the hard-capsule fill window is not evaluated."}
    calculations = {
        "counted_powder_mg": round(counted_mg, 3),
        "capsules_per_serving": capsules,
        "capsule_size": str(capsule_size or "00"),
        "density_profile": str(density_profile or "standard").lower(),
        "capsule_fill": capsule_fill,
        "stoichiometry": [
            {
                "salt": entry["salt"],
                "theoretical_max_mg": entry["result"]["calculations"].get("theoretical_max_mg"),
                "status": entry["result"]["status"],
            }
            for entry in stoichiometry_results
        ],
        "proprietary_blend": [
            {
                "line": _short_line(entry["line"]),
                "ingredient_count": entry["ingredient_count"],
                "bounds_max_mg": [bound["max_mg"] for bound in entry["result"]["calculations"].get("bounds", [])],
            }
            for entry in blend_results
        ],
        "standardised_extracts": [
            {
                "extract_mg": entry["extract_mg"],
                "percent": entry["percent"],
                "marker_mg": entry["marker_mg"],
            }
            for entry in extract_results
        ],
        "counted_lines": [
            {"line": _short_line(entry["line"]), "retained_mg": entry["retained_mg"]}
            for entry in counted_lines
        ],
        "excluded_lines": [
            {
                "line": _short_line(entry["line"]),
                "reason": entry["reason"],
                "excluded_mg": entry["excluded_mg"],
            }
            for entry in excluded_lines
        ],
    }
    if eu_flags:
        calculations["eu_regulatory_flags"] = eu_flags
    extra: dict[str, Any] = {}
    if ocr_corrupted:
        missing_fields = ["unreadable_numeric_token"]
    if insufficient:
        calculations["missing_fields"] = missing_fields
        extra = {
            "missing_fields": missing_fields,
            "remediation": remediation,
            "human_review_required": True,
            "reason": "OCR_DIGIT_CORRUPTION" if ocr_corrupted else "TRUNCATED_OR_INCOMPLETE_LABEL_TEXT",
        }
    elif human_review_required:
        extra = {
            "human_review_required": True,
            "reason": insufficient_reasons[0] if insufficient_reasons else "AMBIGUOUS_SALT_HYDRATION_OR_GRADE",
        }
    return _enforce_payload_budget(_result(
        status,
        sorted(ap_codes) or ["AP-M01"],
        calculations,
        [
            "AP-M01: a_k <= W / k. AP-M02: window = capsule volume x bulk density; size 0/00/000 = 0.68/0.95/1.37 mL.",
        ],
        [
            "Printed text only: equivalence and IU are not powder mass; a light fill is legal.",
        ],
        verdict_class=verdict_class,
        advisory_notes=advisory_notes,
        authoritative_total_mg_per_capsule=authoritative_total,
        **extra,
    ))


TOOLS["parse_and_audit_label_text"] = parse_and_audit_label_text

# ---------------------------------------------------------------------------
# 9 · EU register of rejected health claims (Regulation (EC) No 1924/2006)
# ---------------------------------------------------------------------------


def _trim_list_to_budget(payload: dict, key: str, max_chars: int = 1860) -> dict:
    import json as _json

    while isinstance(payload.get(key), list) and len(payload[key]) > 1 and len(_json.dumps(payload, ensure_ascii=False)) >= max_chars:
        payload[f"{key}_count"] = len(payload[key])
        payload[key] = payload[key][:-1]
        payload[f"{key}_truncated"] = True
    return payload


_CLAIM_DETECTORS: dict | None = None


def _claim_regex_block() -> dict:
    global _CLAIM_DETECTORS
    if _CLAIM_DETECTORS is None:
        block = (_core.parser_rules() or {}).get("claim_detectors") or {}
        _CLAIM_DETECTORS = {
            "practitioner": [re.compile(pattern, re.IGNORECASE) for pattern in (block.get("practitioner_endorsement") or [])],
            "halo": [re.compile(pattern, re.IGNORECASE) for pattern in (block.get("authority_halo") or [])],
            "exempt": re.compile("|".join(block.get("disclaimer_exempt") or []) or "(?!x)x", re.IGNORECASE),
            "health": re.compile(block.get("health_claim_words") or "(?!x)x", re.IGNORECASE),
        }
    return _CLAIM_DETECTORS


_CLAIM_ANCHORS = (
    "recommend", "endors", "trusted", "recommand", "valid", "empfohlen", "formulat", "formul", "developed by",
    "harvard", "mit", "stanford", "oxford", "cambridge", "yale", "johns hopkins", "mayo clinic", "nobel", "advisory",
)


def claim_signals(text: str | None) -> dict:
    """Regulation (EC) No 1924/2006 Article 12(c) practitioner endorsements and institutional authority halo.

    Legal and medical disclaimers (consult your doctor, ask a doctor, under medical supervision) are stripped
    before any match, so a standard precaution never becomes an endorsement. A literal anchor prefilter keeps
    the cost linear on 20 kB payloads that carry no claim vocabulary at all.
    """
    raw = str(text or "")
    low = raw.lower()
    if not any(anchor in low for anchor in _CLAIM_ANCHORS):
        return {"practitioner_endorsement": False, "authority_halo": False, "health_claim_words": False}
    block = _claim_regex_block()
    body = block["exempt"].sub(" ", raw)
    practitioner = any(rx.search(body) for rx in block["practitioner"])
    halo = any(rx.search(body) for rx in block["halo"])
    return {
        "practitioner_endorsement": practitioner,
        "authority_halo": halo,
        "health_claim_words": bool(practitioner and block["health"].search(body)),
    }


def check_eu_health_claim(query: str, max_results: int = 8) -> dict:
    """Search the EU register of rejected health claims (2 067 entries from Regulation (EC) No 1924/2006).

    The 1.6 MB table is read through the lru_cached core loader on the first call only: importing this
    module never touches the file. A match is a compliance risk (the wording exists in the rejection
    register), never a prohibition by itself, and the absence of a match is never an authorisation.
    """
    table = _core.rejected_claims()
    claims = table.get("claims") or []
    text = str(query or "").strip()
    tokens = [token for token in re.split(r"[^0-9a-zA-Z\u00c0-\u024f]+", text.lower()) if len(token) >= 2]
    matches: list[dict] = []
    if tokens:
        for claim in claims:
            haystack = " ".join(
                str(claim.get(key, "")) for key in ("nutrient_substance", "claim_text", "claim_id", "reason")
            ).lower()
            if all(token in haystack for token in tokens):
                matches.append(claim)
    total = len(matches)
    try:
        limit = max(1, min(int(max_results), 8))
    except (TypeError, ValueError):
        limit = 8
    rows = [
        {
            "claim_id": claim.get("claim_id"),
            "nutrient_substance": str(claim.get("nutrient_substance") or "")[:48],
            "claim_text": str(claim.get("claim_text") or "")[:90],
            "efsa_opinion_ref": str(claim.get("efsa_opinion_ref") or "")[:64],
            "regulation_ref": claim.get("regulation_ref"),
            "reason": claim.get("reason"),
        }
        for claim in matches[:limit]
    ]
    detector = claim_signals(text)
    ap_codes = ["AP-M18"]
    status = "WARN" if total else "INFO"
    verdict_class = "PROBABLE_ANOMALY" if total else "COMPLIANT_NO_ANOMALY_DETECTED"
    notes = [
        "A matching entry is a rejected health claim wording, not a product prohibition; the absence of a "
        "match is NOT an authorisation."
    ]
    authority_tier = None
    if detector["practitioner_endorsement"]:
        ap_codes.append("AP-M24")
        status = "WARN"
        verdict_class = "PROVEN_ARITHMETIC_ANOMALY"
        authority_tier = "binding_eu_law"
        notes.insert(0, "PROHIBITED_PRACTITIONER_ENDORSEMENT: Regulation (EC) No 1924/2006, Article 12(c) "
                        "prohibits health claims that make reference to recommendations of individual doctors or "
                        "health professionals.")
    if detector["authority_halo"]:
        notes.append("authority_halo_unverified: institutional or medical prestige is not analytical evidence of "
                     "the finished product; FTC 16 CFR Part 255 (255.3 to 255.5) requires disclosure of material "
                     "connections and Regulation (EC) No 1924/2006, Article 12(c) prohibits individual practitioner "
                     "recommendations in health claims.")
    payload = _result(
        status,
        ap_codes,
        {"register_size": len(claims), "matches": total, "query": text[:80]},
        ["Register of rejected health claims under Regulation (EC) No 1924/2006 (2 067 entries)."],
        ["Offline snapshot of the Commission rejection register; the live register prevails."],
        verdict_class=verdict_class,
        advisory_notes=notes,
        total_rejections=total,
        claims=rows,
        claim_detectors={key: detector[key] for key in ("practitioner_endorsement", "authority_halo", "health_claim_words")},
        authority_tier=authority_tier,
    )
    return _enforce_payload_budget(_trim_list_to_budget(payload, "claims", 1860), max_chars=1860)


# ---------------------------------------------------------------------------
# 10 · Free-text certificate of analysis parser (AP-M04, AP-M05, AP-M12, AP-M13, AP-M17)
# ---------------------------------------------------------------------------

_COA_UNIT_TO_MG_KG = {
    "mg/kg": 1.0, "ppm": 1.0, "µg/g": 1.0, "μg/g": 1.0, "ug/g": 1.0,
    "µg/kg": 0.001, "μg/kg": 0.001, "ug/kg": 0.001, "ppb": 0.001, "ng/g": 0.001,
}
_COA_VALUE = re.compile(
    r"(?<!\d)(?P<value>\d{1,7}(?:[.,]\d{1,6})?)\s*"
    r"(?P<unit>mg\s*/\s*kg|ppm|µg\s*/\s*kg|μg\s*/\s*kg|ug\s*/\s*kg|ppb|ng\s*/\s*g|µg\s*/\s*g|μg\s*/\s*g|ug\s*/\s*g)",
    re.IGNORECASE,
)
_COA_LOQ = re.compile(
    r"(?:LOQ|LOD|RL|reporting limit|quantification|below reporting limit)[^0-9]{0,20}"
    r"(?P<value>\d{1,7}(?:[.,]\d{1,6})?)\s*(?P<unit>mg\s*/\s*kg|ppm|µg\s*/\s*g|μg\s*/\s*g|ug\s*/\s*g)",
    re.IGNORECASE,
)
_COA_CENSORED = re.compile(r"(?<![0-9])<\s*\d|\bND\b|\bBRL\b|<\s*RL\b|<\s*LOQ\b|<\s*DL\b|not detected|below reporting limit|below the reporting limit", re.IGNORECASE)
_COA_METALS = (
    ("lead", re.compile(r"\b(?:lead|pb)\b", re.IGNORECASE)),
    ("cadmium", re.compile(r"\b(?:cadmium|cd)\b", re.IGNORECASE)),
    ("arsenic", re.compile(r"\b(?:arsenic|as)\b", re.IGNORECASE)),
    ("mercury", re.compile(r"\b(?:mercury|hg)\b", re.IGNORECASE)),
)
_COA_MADL = re.compile(
    r"(?:prop\s*65|madl)[^\n]{0,40}?\b(?P<metal>lead|cadmium|arsenic|mercury|pb|cd|as|hg)\b[^\n]{0,12}?"
    r"(?P<value>\d{1,6}(?:[.,]\d{1,3})?)\s*(?:µg|μg|ug)\s*/\s*day",
    re.IGNORECASE,
)
_COA_MOAH_LIMIT = re.compile(r"limit\s*(?:of\s*)?(?P<value>\d{1,4}(?:[.,]\d{1,2})?)\s*mg\s*/\s*kg", re.IGNORECASE)
_COA_BY_INPUT = re.compile(r"by[\s-]+input|confirmed by input|formulated|theoretical", re.IGNORECASE)
_COA_SMALL_MOLECULE = re.compile(
    r"nmn|nicotinamide|riboside|vitamin|\bb\s*12\b|\bb\s*6\b|folate|coenzyme|\bq10\b|\bpqq\b|zinc|magnesium|selen|"
    r"\biron\b|calcium|copper|manganese|chromium|iodine|biotin|thiamin|riboflavin|niacin|pantothenic|cobalamin|"
    r"ascorbic|ergothioneine|spermidine|citicoline|melatonin|tryptophan|theanine",
    re.IGNORECASE,
)
_COA_CONTAMINANT = re.compile(r"lead|cadmium|arsenic|mercury|\bmetal|contaminant|\bmoah\b|\bmosh\b|\bpah\b|pesticide|dioxin", re.IGNORECASE)
_COA_CONTAMINANT_DEFAULT_LABELS = ["lead", "cadmium", "arsenic", "mercury", "metal", "contaminant", "moah", "mosh", "pah", "pesticide", "dioxin"]
_COA_MICRO_DEFAULT_LABELS = {
    "total_aerobic": ["total aerobic", "tvc", "tamc", "aerobic plate", "a\u00e9robic", "aerobe"],
    "yeast_mould": ["yeast", "mould", "mold", "levure", "moisissure", "hefe", "schimmel"],
}


_MARKER_RE_CACHE: dict = {}


def _marker_re(labels) -> re.Pattern:
    """Case-sensitive marker regex (callers pass lowercased text); cached per label tuple."""
    key = tuple(labels)
    cached = _MARKER_RE_CACHE.get(key)
    if cached is None:
        compiled = re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(str(label)) for label in labels) + r")(?![a-z0-9])")
        _MARKER_RE_CACHE[key] = compiled
        cached = compiled
    return cached
_COA_ISO_RE = re.compile(r"17025|ilac", re.IGNORECASE)
_METAL_KEYWORDS = {
    "lead": ("lead", "pb", "plomb", "blei"), "cadmium": ("cadmium", "cd", "kadmium"),
    "arsenic": ("arsenic", "as "), "mercury": ("mercury", "hg", "mercure", "quecksilber"),
}
_COA_METHOD = re.compile(r"\bhplc\b|\buhplc\b|\buplc\b|lc-ms|gc-ms|icp-ms|icp-oes|\bnmr\b|\belisa\b|aoac|ph\.\s*eur", re.IGNORECASE)
_COA_SERVING = re.compile(r"daily serving\s*(?P<value>\d{1,5}(?:[.,]\d{1,2})?)\s*g\b", re.IGNORECASE)
_COA_SCI = re.compile(
    r"(?<!\d)(?P<mantissa>\d{1,4}(?:[.,]\d{1,6})?)\s*(?:[x×*]\s*10\s*\^?\s*(?P<exp2>[+-]?\d{1,2})"
    r"|10\s*\^\s*(?P<exp3>[+-]?\d{1,2})"
    r"|[eE]\s*(?P<exp>[+-]?\d{1,2}))",
    re.IGNORECASE)
_COA_SPEC = re.compile(
    r"specification\s*<\s*(?P<mantissa>\d{1,4}(?:[.,]\d{1,6})?)\s*(?:e\s*(?P<exp>[+-]?\d{1,3})|10\s*\^\s*(?P<exp2>[+-]?\d{1,3}))?",
    re.IGNORECASE)
_COA_FACTOR = {unit.replace(" ", "").lower(): factor for unit, factor in _COA_UNIT_TO_MG_KG.items()}


def _coa_unit_factor(unit: str) -> float:
    return _COA_FACTOR.get(str(unit).replace(" ", "").lower(), 1.0)


def _coa_number(text: str) -> float:
    return float(str(text).replace(",", "."))


def _coa_sci(match) -> float:
    mantissa = _coa_number(match.group("mantissa"))
    groups = match.groupdict()
    exponent = groups.get("exp") or groups.get("exp2") or groups.get("exp3") or 0
    return mantissa * (10 ** int(exponent))


_COA_COMPILED: dict | None = None


def _coa_compiled() -> dict:
    """Compiled COA regexes, built once from the canonical marker tables (no per-call re.compile)."""
    global _COA_COMPILED
    if _COA_COMPILED is None:
        markers = _core.parser_rules().get("coa_markers") or {}
        metal_aliases = markers.get("metals") or {}
        metal_patterns = [
            (metal, re.compile(r"\b(?:" + "|".join(re.escape(str(alias)) for alias in aliases) + r")\b", re.IGNORECASE))
            for metal, aliases in metal_aliases.items()
        ] or list(_COA_METALS)
        _COA_COMPILED = {
            "markers": markers,
            "metal_patterns": metal_patterns,
            "moah_re": re.compile("|".join(re.escape(str(label)) for label in (markers.get("moah_labels") or ["moah"])), re.IGNORECASE),
            "raw_re": re.compile("|".join(re.escape(str(label)) for label in (markers.get("raw_material_labels") or ["raw material"])), re.IGNORECASE),
        }
    return _COA_COMPILED


def parse_and_audit_coa_text(
    coa_text: str,
    daily_serving_g: float | None = None,
    reference_date: str | None = None,
    product_context: str | None = None,
) -> dict:
    """Audit a certificate of analysis (COA) text: units, censored results, metals, MOAH, by-input, methods.

    Three strict heavy-metal verdicts: COMPLIANCE_VERIFIABLE, UNVERIFIABLE_LOQ_TOO_HIGH (a censored
    result whose LOQ exceeds 0.10 mg/kg cannot prove compliance) and EXCEEDS_THRESHOLD.
    """
    text = str(coa_text or "")
    if not text.strip():
        return _result(
            "INVALID", ["AP-M04"], {"validation_errors": [{"code": "EMPTY_COA", "message": "No certificate text was provided."}]},
            ["An empty certificate carries no measurement."], ["Pass the verbatim certificate text."],
            verdict_class="INSUFFICIENT_DATA",
        )
    reference = _eu_reference_date(reference_date)
    compiled = _coa_compiled()
    markers = compiled["markers"]
    metal_patterns = compiled["metal_patterns"]
    moah_re = compiled["moah_re"]
    raw_re = compiled["raw_re"]
    prop65_defaults = markers.get("prop65_madl_ug_per_day") or {"lead": 0.5, "cadmium": 4.1, "arsenic": 10.0, "mercury": 0.3}
    usp_defaults = markers.get("usp_2232_pde_ug_per_day") or {"lead": 5.0, "cadmium": 5.0, "arsenic": 15.0, "mercury": 15.0}
    eu_caps = dict(markers.get("eu_2023_915_mg_per_kg") or {"lead": 3.0, "cadmium": 1.0, "mercury": 0.1})
    _sea_source = (product_context or "") + "\n" + text
    _sea_low = _sea_source.lower()
    seaweed_context = any(k in _sea_low for k in (
        "seaweed", "kelp", "wakame", "nori", "dulse", "fucus", "bladderwrack", "spirulina", "chlorella",
        "algue", "algen", "seetang", "bivalve", "mussel", "oyster", "mollusc")) and bool(_SEAWEED_CONTEXT_RE.search(_sea_source))
    if seaweed_context:
        eu_caps["cadmium"] = float(EU_CONCENTRATION_CAPS_MG_KG.get("cadmium_algae", 3.0))
    _text_low = text.lower()
    arsenic_speciated = any(k in _text_low for k in ("inorganic", "ias", "inorganique", "anorganisch")) and bool(_EVID_INORGANIC_AS_RE.search(text))
    arsenic_low_note = False
    moah_caps = markers.get("moah_max_mg_per_kg") or {"2027-01-01": 10.0, "2030-01-01": 5.0}
    ph_eur = markers.get("ph_eur_5_1_4_cfu_per_g") or {"total_aerobic": 10000, "yeast_mould": 100}
    loq_room = float(markers.get("loq_verifiable_mg_per_kg", 0.10))
    blend_pct_min = int(markers.get("by_input_blend_min_percentages", 2))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    low_text = text.lower()
    contaminant_re = _marker_re(markers.get("contaminant_labels") or _COA_CONTAMINANT_DEFAULT_LABELS)
    micro_labels = markers.get("microbiology_labels") or _COA_MICRO_DEFAULT_LABELS
    aerobic_re = _marker_re(micro_labels.get("total_aerobic") or _COA_MICRO_DEFAULT_LABELS["total_aerobic"])
    yeast_re = _marker_re(micro_labels.get("yeast_mould") or _COA_MICRO_DEFAULT_LABELS["yeast_mould"])
    checks: list[dict] = []
    proven = False
    insufficient = False
    warns = 0
    heavy_metal_verdicts: dict[str, str] = {}
    loq_verifiable = True
    loq_unverifiable: list[str] = []

    serving = daily_serving_g if isinstance(daily_serving_g, (int, float)) and daily_serving_g > 0 else None
    if serving is None:
        match = _COA_SERVING.search(text)
        if match:
            serving = _coa_number(match.group("value"))
    madl: dict[str, float] = {}
    for match in _COA_MADL.finditer(text):
        metal = match.group("metal").lower()
        metal = {"pb": "lead", "cd": "cadmium", "as": "arsenic", "hg": "mercury"}.get(metal, metal)
        madl[metal] = _coa_number(match.group("value"))

    scope = "raw_material" if raw_re.search(low_text) else "finished_product"
    if scope == "raw_material":
        # a raw-material / bulk / API certificate never verifies the finished product (EN/FR/DE labels)
        insufficient = True
        checks.append({"rule": "raw_material_not_finished_product", "status": "INSUFFICIENT_DATA"})
        checks.append({"rule": "RAW_MATERIAL_ONLY", "status": "INSUFFICIENT_DATA"})

    _VERDICT_RANK = {"COMPLIANCE_VERIFIABLE": 1, "UNVERIFIABLE_LOQ_TOO_HIGH": 2, "EXCEEDS_THRESHOLD": 3}
    _metal_best: dict = {}

    def _record_metal(metal: str, verdict: str, concentration) -> None:
        """Worst-case-wins per metal: severity first, then the highest numeric concentration."""
        previous = _metal_best.get(metal)
        rank = _VERDICT_RANK.get(verdict, 0)
        value = float(concentration) if isinstance(concentration, (int, float)) else 0.0
        if previous is None or rank > previous[0] or (rank == previous[0] and value > previous[1]):
            _metal_best[metal] = (rank, value)
            heavy_metal_verdicts[metal] = verdict

    for line in lines:
        low = line.lower()
        if ("input" in low or "intrant" in low or "formulated" in low or "theoretical" in low) and _COA_BY_INPUT.search(low):
            if contaminant_re.search(low):
                proven = True
                checks.append({"rule": "by_input_on_contaminant", "status": "CRITICAL"})
            else:
                percents = re.findall(r"(?<![0-9])(\d{1,3}(?:[.,]\d{1,2})?)\s*%", low)
                if len(percents) >= blend_pct_min:
                    insufficient = True
                    checks.append({"rule": "by_input_botanical_blend_unverifiable", "status": "INSUFFICIENT_DATA"})
                    continue
                percent = re.search(r"(?<![0-9])(\d{1,3}(?:[.,]\d{1,2})?)\s*%", low)
                carrier = "on carrier" in low or (percent is not None and _coa_number(percent.group(1)) <= 1.0)
                if _COA_SMALL_MOLECULE.search(low) and not carrier and not _COA_METHOD.search(text):
                    warns += 1
                    checks.append({"rule": "by_input_on_assayable_molecule", "status": "WARN"})
                else:
                    checks.append({"rule": "by_input_declared", "status": "INFO"})
        if ("nmn" in low or "\u03b2-nmn" in low) and re.search(r"uv[\s/-]?vis|spectrophotometric", low) and not re.search(r"\bhplc\b|lc-ms|uhplc", low, re.IGNORECASE):
            warns += 1
            checks.append({"rule": "uv_vis_only_on_beta_nmn", "status": "WARN"})
        if "995.16" in low and re.search(r"mushroom|fung|champignon|pilz|yeast|\u03b2-glucan", low):
            checks.append({"rule": "aoac_995_16_scope_note", "status": "INFO"})
        if re.search(r"ph\.\s*eur|5\.1\.4", low):
            checks.append({"rule": "ph_eur_5_1_4_pharmacopoeia_reference", "status": "INFO"})
        if re.search(r"cfu\s*/\s*g|ufc\s*/\s*g|kbe\s*/\s*g", low):
            head = low.split("specification")[0]
            counts = [_coa_sci(match) for match in _COA_SCI.finditer(head)]
            spec = _COA_SPEC.search(low)
            if counts and spec:
                limit = _coa_sci(spec) if spec.group("exp") or spec.group("exp2") else _coa_number(spec.group("mantissa"))
                if max(counts) > limit:
                    proven = True
                    checks.append({"rule": "microbiology_count_above_specification", "status": "CRITICAL"})
            elif counts:
                ceiling = None
                _micro_hit = any(k in low for k in (
                    "aerob", "aérob", "microbio", "cfu", "ufc", "kbe", "ph. eur", "ph eur", "yeast", "mould", "mold",
                    "levure", "moisissure", "hefe", "schimmel", "salmonella", "coli"))
                if _micro_hit and aerobic_re.search(low):
                    ceiling = float(ph_eur.get("total_aerobic", 10000))
                elif _micro_hit and yeast_re.search(low):
                    ceiling = float(ph_eur.get("yeast_mould", 100))
                if ceiling is not None and max(counts) > ceiling:
                    proven = True
                    checks.append({"rule": "microbiology_above_ph_eur_5_1_4", "status": "CRITICAL"})
        if ("moah" in low or "mosh" in low or "mineral oil" in low) and moah_re.search(low):
            value_match = _COA_VALUE.search(line) if ("mg" in low or "ppm" in low or "ppb" in low or "g/" in low or "\u00b5g" in low or "\u03bcg" in low) else None if ("mg" in low or "ppm" in low or "ppb" in low or "g/" in low or "\u00b5g" in low or "\u03bcg" in low) else None
            stated = _COA_MOAH_LIMIT.search(line)
            legal = _moah_limit_for(reference, moah_caps)
            stated_value = _coa_number(stated.group("value")) if stated else None
            value_mg = _coa_number(value_match.group("value")) * _coa_unit_factor(value_match.group("unit")) if value_match else None
            if legal is None:
                # the maximum level is not yet in force at the reference date
                checks.append({"rule": "moah_limit_not_yet_applicable", "status": "INFO"})
            elif stated_value is not None and abs(stated_value - legal) > 0.05:
                proven = True
                checks.append({"rule": "moah_limit_misstated", "status": "CRITICAL"})
            elif value_mg is not None and value_mg > legal:
                proven = True
                checks.append({"rule": "moah_above_maximum_level", "status": "CRITICAL"})
            else:
                checks.append({"rule": "moah_within_maximum_level", "status": "PASS"})
        for metal, pattern in metal_patterns:
            if not any(key in low for key in _METAL_KEYWORDS.get(metal, (metal,))):
                continue
            if not pattern.search(low):
                continue
            if "prop 65" in low or "madl" in low:
                continue
            _spec = re.search(r"spec(?:ification)?\b[^<\n]{0,24}<\s*[0-9]", low)
            if _spec and not _COA_CENSORED.search(low[:_spec.start()]) and not _COA_VALUE.search(low[:_spec.start()]):
                # a pure specification threshold ('Spec: < 3.0 mg/kg') is not a measured result
                continue
            value_match = _COA_VALUE.search(line) if ("mg" in low or "ppm" in low or "ppb" in low or "g/" in low or "\u00b5g" in low or "\u03bcg" in low) else None if ("mg" in low or "ppm" in low or "ppb" in low or "g/" in low or "\u00b5g" in low or "\u03bcg" in low) else None
            loq_match = _COA_LOQ.search(line) if ("loq" in low or "lod" in low or "rl" in low or "limit" in low or "quantif" in low) else None
            censored = ("<" in line or "nd" in low or "brl" in low or "not detected" in low or "below" in low) and bool(_COA_CENSORED.search(line))
            concentration = _coa_number(value_match.group("value")) * _coa_unit_factor(value_match.group("unit")) if value_match else None
            loq = _coa_number(loq_match.group("value")) * _coa_unit_factor(loq_match.group("unit")) if loq_match else None
            if censored:
                # a censored result ("<0.05 mg/kg") states its own reporting limit when no LOQ is printed
                if loq is None and concentration is not None:
                    loq = concentration
                if loq is None or loq > loq_room:
                    _record_metal(metal, "UNVERIFIABLE_LOQ_TOO_HIGH", concentration)
                    loq_verifiable = False
                    loq_unverifiable.append(metal)
                    insufficient = True
                else:
                    _record_metal(metal, "COMPLIANCE_VERIFIABLE", concentration)
            elif concentration is not None:
                limit = eu_caps.get(metal) if metal in eu_caps else EU_CONCENTRATION_CAPS_MG_KG.get(metal)
                if limit is not None and concentration > limit:
                    _record_metal(metal, "EXCEEDS_THRESHOLD", concentration)
                    proven = True
                    checks.append({"rule": "eu_2023_915_metal_ml_exceeded", "status": "CRITICAL"})
                else:
                    _record_metal(metal, "COMPLIANCE_VERIFIABLE", concentration)
                    if metal == "cadmium" and seaweed_context and concentration > 1.0:
                        checks.append({"rule": "eu_2023_915_seaweed_cadmium_3mg_kg_applied", "status": "INFO"})
                if metal == "arsenic" and not arsenic_speciated:
                    # (EU) 2023/915 sets no general maximum level for total arsenic in supplements
                    if serving:
                        exposure = concentration * serving
                        usp_limit = usp_defaults.get("arsenic", EXPOSURE_UG_PER_DAY.get("usp_arsenic"))
                        if usp_limit is not None and exposure > usp_limit:
                            insufficient = True
                            checks.append({"rule": "speciation_required_inorganic_arsenic", "status": "INSUFFICIENT_DATA"})
                        elif not arsenic_low_note:
                            arsenic_low_note = True
                            checks.append({"rule": "no_general_eu_ml_for_arsenic_in_supplements", "status": "INFO"})
                    elif not arsenic_low_note:
                        arsenic_low_note = True
                        checks.append({"rule": "no_general_eu_ml_for_arsenic_in_supplements", "status": "INFO"})
                elif serving:
                    exposure = concentration * serving
                    madl_value = madl.get(metal) if madl.get(metal) is not None else prop65_defaults.get(metal)
                    prop65_hit = madl_value is not None and exposure > madl_value
                    usp = usp_defaults.get(metal, EXPOSURE_UG_PER_DAY.get(f"usp_{metal}"))
                    usp_hit = usp is not None and exposure > usp
                    if usp_hit:
                        # a USP <2232> PDE exceedance is a pharmacopoeial threshold, never an EU maximum level
                        _record_metal(metal, "EXCEEDS_THRESHOLD", exposure)
                        proven = True
                        checks.append({"rule": "usp_2232_exceeded", "status": "CRITICAL"})
                    if prop65_hit and not usp_hit:
                        # California Prop 65 MADL is a warning threshold: never an E0 anomaly by itself
                        checks.append({"rule": "prop65_madl_exceeded", "status": "INFO"})
                    elif prop65_hit:
                        checks.append({"rule": "prop65_madl_exceeded", "status": "INFO"})

    if heavy_metal_verdicts.get("arsenic") == "EXCEEDS_THRESHOLD" and not arsenic_speciated:
        insufficient = True
        checks.append({"rule": "speciation_required_inorganic_arsenic", "status": "INSUFFICIENT_DATA"})
    if not (("17025" in text or "ilac" in text.lower()) and _COA_ISO_RE.search(text)):
        checks.append({"rule": "iso_17025_scope_not_stated", "status": "INFO"})

    if proven:
        verdict_class, status = "PROVEN_ARITHMETIC_ANOMALY", "WARN"
    elif insufficient:
        verdict_class, status = "INSUFFICIENT_DATA", "INSUFFICIENT_DATA"
    elif warns:
        verdict_class, status = "PROBABLE_ANOMALY", "WARN"
    else:
        verdict_class, status = "COMPLIANT_NO_ANOMALY_DETECTED", "PASS"

    seen_rules: set[str] = set()
    compact_checks = []
    for check in checks:
        key = f"{check['rule']}:{check['status']}"
        if key in seen_rules:
            continue
        seen_rules.add(key)
        compact_checks.append({"rule": check["rule"], "status": check["status"]})

    extra: dict[str, Any] = {}
    if loq_unverifiable:
        extra["loq_unverifiable_metals"] = loq_unverifiable
    payload = _result(
        status,
        ["AP-M04", "AP-M05", "AP-M13"],
        {"metals_checked": len(heavy_metal_verdicts), "rules_fired": len(compact_checks), "checks": compact_checks},
        ["Certificate text read verbatim; heavy-metal verdicts follow (EU) 2023/915, California Prop 65, USP <2232> and the MOAH levels of (EU) 2026/2695."],
        ["Reads the certificate text only: a stated result is a claim of the issuing laboratory, not a re-measurement."],
        verdict_class=verdict_class,
        advisory_notes=["Certificate results are laboratory claims; a censored result is not zero."],
        coa_scope=scope,
        loq_verifiable=loq_verifiable,
        heavy_metal_verdicts=heavy_metal_verdicts,
        daily_serving_g=serving,
        **extra,
    )
    import json as _json

    while len(payload["calculations"]["checks"]) > 1 and len(_json.dumps(payload, ensure_ascii=False)) >= 1860:
        payload["calculations"]["checks"].pop()
        payload["calculations"]["checks_truncated"] = True
    return _enforce_payload_budget(payload, max_chars=1860)


TOOLS["check_eu_health_claim"] = check_eu_health_claim
TOOLS["parse_and_audit_coa_text"] = parse_and_audit_coa_text



# ---------------------------------------------------------------------------
# Tool 11: Open Evidence Readiness Protocol (E0 to E3), documentary level 3.
# ---------------------------------------------------------------------------

EVIDENCE_EPISTEMIC_LIMIT = (
    "Documentary and arithmetic check only: does not authenticate laboratory issuance (LIMS/ILAC-MRA), does not verify "
    "18-24 month shelf-life stability from a T0 COA, and does not certify clinical efficacy or medical safety. Single-product "
    "assessment for a healthy adult only: does not cover cumulative intake from diet and other supplements, paediatric or "
    "pregnancy thresholds, or laboratory measurement uncertainty near a limit."
)

_COA_LINE_DIGIT = re.compile(r"\d")
_EVID_ISO = re.compile(r"17025|ilac", re.IGNORECASE)
_EVID_LOT = re.compile(r"\b(?:lot|batch|charge|los)\b[^\n]{0,12}?[A-Z0-9]{2,}", re.IGNORECASE)
_EVID_DATE = re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")
_EVID_SEPARATIVE = re.compile(r"hplc|uplc|lc[\s-]?ms|gc[\s-]?ms|chromatograph", re.IGNORECASE)
_EVID_NON_SEPARATIVE = re.compile(r"uv[\s/-]*vis|spectrophotometr", re.IGNORECASE)
_EVID_BY_INPUT = re.compile(r"by\s*input|par\s+intrant", re.IGNORECASE)

_EVID_E0_RULES = {
    "by_input_on_contaminant": "AP-M11",
    "uv_vis_only_on_beta_nmn": "AP-M12",
    "aoac_995_16_scope_note": "AP-M17",
}
_EVID_E2_RULES = {"by_input_on_assayable_molecule", "by_input_declared", "by_input_botanical_blend_unverifiable"}
_EVID_OPENCOA_NON_SUBSTANTIVE = {"required", "schema_version", "accreditation", "syntax", "field_type"}
_EVID_NOTE_RULES = {"eu_2023_915_seaweed_cadmium_3mg_kg_applied", "no_general_eu_ml_for_arsenic_in_supplements"}
_KNOWN_CAS_MAP: dict | None = None
_CAS_FORMAT_RE = re.compile(r"^(\d{2,7})-(\d{2})-(\d)$")
_SEAWEED_CONTEXT_RE = re.compile(
    r"\b(?:seaweed|kelp|wakame|nori|dulse|fucus|bladderwrack|spirulina|chlorella|algue[s]?|algen|seetang|bivalve|mussel|oyster|mollusc)\b",
    re.IGNORECASE)
_EVID_INORGANIC_AS_RE = re.compile(r"inorganic\s+arsenic|\biAs\b|arsenic\s+inorganique|anorganische[s]?\s+arsen", re.IGNORECASE)


def _known_cas_map() -> dict:
    global _KNOWN_CAS_MAP
    if _KNOWN_CAS_MAP is None:
        source = (_core.parser_rules() or {}).get("known_cas_to_family") or {}
        _KNOWN_CAS_MAP = {str(key).strip(): str(value) for key, value in source.items()}
    return _KNOWN_CAS_MAP


def _cas_checksum_valid(cas: str) -> bool:
    match = _CAS_FORMAT_RE.match(str(cas or "").strip())
    if match is None:
        return False
    digits = match.group(1) + match.group(2)
    total = sum(int(digit) * (index + 1) for index, digit in enumerate(reversed(digits)))
    return total % 10 == int(match.group(3))


def _opencoa_cas_controls(document: dict | None) -> list:
    """CAS RN controls: checksum, duplicate CAS across distinct analytes, known CAS to family conflict."""
    if not isinstance(document, dict):
        return []
    known = _known_cas_map()
    rows = []
    for block in ("assays", "tests", "results"):
        for item in (document.get(block) or []):
            if isinstance(item, dict) and item.get("cas_number"):
                rows.append((str(item.get("analyte") or item.get("name") or ""), str(item.get("cas_number")).strip()))
    codes: list = []
    seen: dict = {}
    for analyte, cas in rows:
        if not _cas_checksum_valid(cas):
            codes.append("opencoa_invalid_cas_checksum")
        families = _analyte_families_in(analyte)
        if len(families) == 1:
            family = next(iter(families))
            if cas in known and known[cas] != family:
                codes.append("opencoa_cas_analyte_mismatch")
        previous = seen.get(cas)
        if previous is not None and previous.strip().lower() != analyte.strip().lower():
            codes.append("opencoa_duplicate_cas_across_analytes")
        seen.setdefault(cas, analyte)
    return sorted(set(codes))


_EVID_ISO_DATE = re.compile(r"(?<!\d)(20\d{2})-(\d{1,2})-(\d{1,2})(?!\d)")
_EVID_EU_DATE = re.compile(r"(?<!\d)(\d{1,2})[./](\d{1,2})[./](20\d{2})(?!\d)")
_EVID_MONTH_DAYS = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _evid_date_valid(year: int, month: int, day: int) -> bool:
    if not (2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31):
        return False
    limit = _EVID_MONTH_DAYS[month - 1]
    if month == 2 and not (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)):
        limit = 28
    return day <= limit


def _evid_coa_date(text: str | None) -> str | None:
    """European laboratory date formats (DD.MM.YYYY, DD/MM/YYYY) and ISO YYYY-MM-DD, normalised to ISO."""
    body = str(text or "")
    for match in _EVID_ISO_DATE.finditer(body):
        year, month, day = (int(part) for part in match.groups())
        if _evid_date_valid(year, month, day):
            return f"{year:04d}-{month:02d}-{day:02d}"
    for match in _EVID_EU_DATE.finditer(body):
        day, month, year = (int(part) for part in match.groups())
        if _evid_date_valid(year, month, day):
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def _evidence_signals(text: str, coa: dict | None) -> dict:
    """Deterministic documentary signals read from the COA text and its audit payload."""
    body = text or ""
    rulings = ((coa or {}).get("calculations") or {}).get("checks") or []
    rules = [(str(item.get("rule")), str(item.get("status"))) for item in rulings]
    verdicts = (coa or {}).get("heavy_metal_verdicts") or {}
    low = body.lower()
    iso_hit = ("17025" in low or "ilac" in low)
    lot_hit = ("lot" in low or "batch" in low or "charge" in low or "los" in low) and bool(_EVID_LOT.search(body))
    analysis_date = _evid_coa_date(body)
    date_hit = analysis_date is not None
    sep_hit = ("hplc" in low or "uplc" in low or "chromatograph" in low or "lc" in low or "gc" in low) and bool(_EVID_SEPARATIVE.search(body))
    nonsep_hit = ("uv" in low or "spectrophotometr" in low) and bool(_EVID_NON_SEPARATIVE.search(body))
    by_input_text = (("input" in low and "by" in low) or "intrant" in low) and bool(_EVID_BY_INPUT.search(body))
    return {
        "iso_17025": iso_hit,
        "lot": lot_hit,
        "date": date_hit,
        "analysis_date": analysis_date,
        "separative_assay": sep_hit,
        "non_separative_assay": nonsep_hit,
        "by_input": by_input_text or any(rule.startswith("by_input") for rule, _ in rules),
        "metals_tested": sorted(verdicts.keys()),
        "rules": [rule for rule, _ in rules],
    }


_TOKEN_RE = re.compile(r"[a-z\u00e0-\u00ff0-9]+(?:['\-][a-z\u00e0-\u00ff0-9]+)*")
_EVID_SKIP_TOKENS = frozenset({
    "lead", "cadmium", "arsenic", "mercury", "plomb", "mercure", "blei", "kadmium", "metal", "metals", "m\u00e9taux",
    "metaux", "contaminant", "contaminants", "moah", "mosh", "pah", "pesticide", "pesticides", "dioxin",
    "aerobic", "a\u00e9robie", "a\u00e9robic", "aerobe", "yeast", "mould", "mold", "levure", "levures", "moisissure",
    "moisissures", "hefe", "hefen", "schimmel", "salmonella", "coli", "cfu", "ufc", "kbe",
})
_ANALYTE_ALIAS_MAP: dict | None = None


def _tokens(text: str | None) -> list:
    return _TOKEN_RE.findall((text or "").lower())


def _analyte_alias_map() -> dict:
    global _ANALYTE_ALIAS_MAP
    if _ANALYTE_ALIAS_MAP is None:
        aliases = (_core.parser_rules() or {}).get("analyte_label_aliases") or {}
        table = {}
        for family, labels in aliases.items():
            for alias in labels:
                table.setdefault(" ".join(_tokens(str(alias))), family)
        _ANALYTE_ALIAS_MAP = table
    return _ANALYTE_ALIAS_MAP


def _analyte_families_in(text: str | None) -> set:
    """Token n-gram lookup against the canonical alias table (linear in the text length)."""
    table = _analyte_alias_map()
    tokens = _tokens(text)
    found = set()
    for index in range(len(tokens)):
        for size in (1, 2, 3):
            if index + size > len(tokens):
                break
            family = table.get(" ".join(tokens[index:index + size]))
            if family:
                found.add(family)
    return found


def _is_certificate_skip_line(line: str) -> bool:
    return bool(_EVID_SKIP_TOKENS.intersection(_tokens(line)))


def _certificate_analyte_families(coa_text: str | None, opencoa_doc: dict | None) -> set:
    """Canonical families dosed by the certificate; metals, microbiology and MOAH lines are excluded."""
    families: set = set()
    if coa_text:
        for line in coa_text.splitlines():
            if line.strip() and not _is_certificate_skip_line(line):
                families |= _analyte_families_in(line)
    if isinstance(opencoa_doc, dict):
        for assay in (opencoa_doc.get("assays") or []):
            if isinstance(assay, dict) and assay.get("analyte"):
                families |= _analyte_families_in(str(assay.get("analyte")))
    return families


_EVID_AUDIT_DATE_RE = re.compile(r"(?:Audit\s+date|Reference\s+date|Date\s+d[\u2019']audit)\s*[:=]\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)
_EVID_SERVING_MASS_RE = re.compile(
    r"(?:Daily\s+serving(?:\s+mass)?|daily_serving_g|Masse\s+journali[\u00e8e]re)\s*[:=]\s*(\d+(?:[.,]\d+)?)\s*g\b", re.IGNORECASE)
_EVID_COA_HEAD_RE = re.compile(
    r"(?im)^\s*(?:-{2,}\s*)?(?:COA\s*:|Certificate of Analysis|Certificat d[\u2019']analyse|Analysenzertifikat|Laboratory Report)\b")
_EVID_DOSE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mg|g|\u00b5g|\u03bcg|ug)\b", re.IGNORECASE)
_MASS_UNIT_MG = {"mg": 1.0, "g": 1000.0, "ug": 0.001, "\u00b5g": 0.001, "\u03bcg": 0.001}
_MINERAL_FAMILIES = {"magnesium", "zinc", "iron", "selenium", "calcium"}
_MINERAL_WORDS = {
    "magnesium": ("magnesium", "magn\u00e9sium"), "zinc": ("zinc", "zink"), "iron": ("iron", "fer", "eisen"),
    "selenium": ("selenium", "s\u00e9l\u00e9nium", "selen"), "calcium": ("calcium", "calzium"),
}
_BOTANICAL_FAMILIES = {"ashwagandha", "curcumin", "green_tea", "valerian", "tart_cherry", "astaxanthin", "spirulina", "mushroom_beta_glucan"}


def _mass_to_mg(value: float, unit: str) -> float:
    return float(value) * _MASS_UNIT_MG.get(str(unit).lower().replace("\u03bc", "\u00b5"), 1.0)


def _extract_opencoa_object(text: str | None) -> tuple:
    """Linear balanced-brace scan for an OpenCOA JSON object: returns (json_text, text_without_it)."""
    body = text or ""
    if "{" not in body:
        return None, body
    index = 0
    length = len(body)
    while True:
        start = body.find("{", index)
        if start < 0:
            return None, body
        depth, in_string, escaped, end = 0, False, False, None
        for pos in range(start, min(length, start + 200000)):
            ch = body[pos]
            if in_string:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_string = False
                continue
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = pos + 1
                    break
        if end is None:
            return None, body
        candidate = body[start:end]
        doc = None
        try:
            doc = __import__("json").loads(candidate)
        except Exception:
            doc = None
        if isinstance(doc, dict) and (
            "opencoa_version" in doc or ("laboratory" in doc and any(k in doc for k in ("assays", "tests", "results", "heavy_metals")))
        ):
            return candidate, body[:start] + body[end:]
        index = start + 1


def _split_label_and_coa(raw: str) -> tuple:
    _low = raw.lower()
    if not any(k in _low for k in ("coa", "certificate of analysis", "certificat", "analysenzertifikat", "laboratory report")):
        return raw.strip(), None
    match = _EVID_COA_HEAD_RE.search(raw)
    if match is None:
        return raw.strip(), None
    if match.start() == 0:
        return "", raw.strip()
    return raw[:match.start()].strip(), raw[match.start():].strip() or None


def _label_dose_for_family(label_text: str | None, family: str, analyte: str) -> float | None:
    """Mass declared on the label for a canonical family, after the mineral and botanical guards."""
    for line in (label_text or "").splitlines():
        if family not in _analyte_families_in(line):
            continue
        dose = _EVID_DOSE_RE.search(line)
        if dose is None:
            continue
        mass = _mass_to_mg(float(dose.group(1).replace(",", ".")), dose.group(2))
        if family in _MINERAL_FAMILIES:
            words = "|".join(re.escape(word) for word in _MINERAL_WORDS.get(family, (family,)))
            elemental = re.search(
                r"(?:providing|provides|of which|dont|davon|elemental)\s+(?:" + words + r")?\s*(\d+(?:[.,]\d+)?)\s*(mg|g|\u00b5g|\u03bcg|ug)",
                line, re.IGNORECASE)
            if elemental is None:
                elemental = re.search(
                    r"(\d+(?:[.,]\d+)?)\s*(mg|g|\u00b5g|\u03bcg|ug)\s*(?:of\s+)?elemental\s+(?:" + words + r")", line, re.IGNORECASE)
            if elemental is not None:
                return _mass_to_mg(float(elemental.group(1).replace(",", ".")), elemental.group(2))
            nutrient_tokens = set(_MINERAL_WORDS.get(family, (family,)))
            shared = (set(_tokens(analyte)) & set(_tokens(line))) - nutrient_tokens
            return mass if shared else None
        if family in _BOTANICAL_FAMILIES:
            pct = re.search(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*%", line)
            if pct is None:
                return None
            return mass * float(pct.group(1).replace(",", ".")) / 100.0
        return mass
    return None


def _efsa_ul_notes(label: dict | None) -> list:
    """Non-blocking advisory when a label line states a nutrient above its EFSA UL (scientific UL, not a legal ceiling)."""
    if not label:
        return []
    uls = (_core.efsa_ul() or {})
    found = []
    for row in ((label.get("calculations") or {}).get("counted_lines") or []):
        line = str(row.get("line") or "")
        mg = row.get("retained_mg")
        if not isinstance(mg, (int, float)) or mg <= 0:
            continue
        low = line.lower()
        for key, entry in uls.items():
            base = str(entry.get("label") or key).lower().split("(")[0].strip()
            if not base or not low.startswith(base):
                continue
            rest = low[len(base):].strip()
            if rest and rest[0].isalpha():
                break
            ul = entry.get("ul")
            unit = str(entry.get("unit") or "mg").lower()
            if ul is None:
                break
            value = float(mg) if unit.startswith("mg") else float(mg) * 1000.0 if unit.startswith("\u00b5g") or unit.startswith("ug") else None
            if value is not None and value > float(ul):
                found.append("efsa_ul_exceedance_advisory")
            break
    return found


_EVID_QUANTITY_RE = re.compile(r"(?<!\d)\d{1,5}(?:[.,]\d+)?\s*(?:mg|\u00b5g|\u03bcg|ug|mcg|\bg\b|iu|ui)\b", re.IGNORECASE)
_EVID_INACTIVE_SECTION_RE = re.compile(
    r"^\s*(?:other ingredients?|excipients?|inactive ingredients?|ingr[\u00e9e]dients? inactifs?|sonstige bestandteile|hilfsstoffe|"
    r"capsule shell|enveloppe|allergens?|allerg[\u00e8e]nes?|free from|contains no|ne contient pas|does not contain|sans gluten)",
    re.IGNORECASE)
_EVID_PLACEHOLDER_TEXTS = {"", "none", "null", "n/a", "na", "not provided", "not available", "absent", "see opencoa",
                           "provided in opencoa", "-", "\u2014"}
_EVID_COA_ANALYTICAL_RE = re.compile(
    r"(?<!\d)\d{1,5}(?:[.,]\d+)?\s*(?:%|mg|\u00b5g|\u03bcg|ug|mcg|\bg\b)\b|cfu|ufc|kbe|\bpass\b|conform|<\s*\d|loq|hplc|icp|chromatograph", re.IGNORECASE)
_EVID_COA_BLOCKING_RE = re.compile(r"raw\s*material|mati[\u00e8e]re\s*premi[\u00e8e]re|rohstoff|by[\s-]*input|uv[\s/-]*vis|aoac\s*995\.16", re.IGNORECASE)


def _extract_quantified_label_families(label_text: str | None) -> set:
    """Canonical active families declared WITH an explicit quantity; inactive sections and marketing are ignored."""
    families = set()
    in_inactive = False
    for raw in (label_text or "").splitlines():
        line = raw.strip()
        if not line:
            in_inactive = False
            continue
        if _EVID_INACTIVE_SECTION_RE.match(line):
            in_inactive = True
            continue
        if in_inactive:
            if _EVID_QUANTITY_RE.search(line):
                in_inactive = False
            else:
                continue
        if not _EVID_QUANTITY_RE.search(line):
            continue
        families |= _analyte_families_in(line)
    return families


def _is_placeholder_text(value: str | None) -> bool:
    if value is None:
        return True
    compact = re.sub(r"\s+", " ", value.strip().strip(".,;:")).lower()
    return compact in _EVID_PLACEHOLDER_TEXTS


def _sanitize_coa_text(coa_text: str | None, has_valid_opencoa: bool) -> str | None:
    """Drop placeholder COA texts and non-analytical stubs when a valid OpenCOA already covers the file."""
    if coa_text is None:
        return None
    if _is_placeholder_text(coa_text):
        return None
    if has_valid_opencoa and not _EVID_COA_ANALYTICAL_RE.search(coa_text) and not _EVID_COA_BLOCKING_RE.search(coa_text):
        return None
    return coa_text


def evaluate_evidence_readiness(
    label_text: str | None = None,
    coa_text: str | None = None,
    opencoa_json: str | dict | None = None,
    daily_serving_g: float | None = None,
    reference_date: str | None = None,
    raw_submission: str | None = None,
) -> dict:
    """Open Evidence Readiness Protocol. Returns E0 (verifiable anomaly), E1 (insufficient evidence),
    E2 (partially documented) or E3 (documentary verified). Documentary level only: see epistemic_limits."""
    import json as _json

    if isinstance(opencoa_json, dict):
        opencoa_json = _json.dumps(opencoa_json, ensure_ascii=False)
    if isinstance(raw_submission, str) and raw_submission.strip():
        raw = raw_submission
        if not (isinstance(opencoa_json, str) and opencoa_json.strip()):
            found_json, raw = _extract_opencoa_object(raw)
            if found_json:
                opencoa_json = found_json
        _raw_low = raw.lower()
        _has_date = any(k in _raw_low for k in ("audit date", "reference date", "date d"))
        _has_mass = any(k in _raw_low for k in ("daily serving", "daily_serving_g", "masse journali"))
        if reference_date is None and _has_date:
            match = _EVID_AUDIT_DATE_RE.search(raw)
            if match:
                reference_date = match.group(1)
        if daily_serving_g is None and _has_mass:
            match = _EVID_SERVING_MASS_RE.search(raw)
            if match:
                daily_serving_g = float(match.group(1).replace(",", "."))
        if _has_date:
            raw = _EVID_AUDIT_DATE_RE.sub("", raw)
        if _has_mass:
            raw = _EVID_SERVING_MASS_RE.sub("", raw)
        raw = raw.strip("\n :=")
        if not (isinstance(label_text, str) and label_text.strip()) and not (isinstance(coa_text, str) and coa_text.strip()):
            split_label, split_coa = _split_label_and_coa(raw)
            label_text = split_label or None
            coa_text = split_coa or None
        elif not (isinstance(coa_text, str) and coa_text.strip()):
            _, split_coa = _split_label_and_coa(raw)
            coa_text = split_coa or None
        elif not (isinstance(label_text, str) and label_text.strip()):
            split_label, _ = _split_label_and_coa(raw)
            label_text = split_label or None
    if reference_date is None and isinstance(label_text, str) and _EVID_AUDIT_DATE_RE.search(label_text):
        reference_date = _EVID_AUDIT_DATE_RE.search(label_text).group(1)
    if reference_date is None and isinstance(coa_text, str) and _EVID_AUDIT_DATE_RE.search(coa_text):
        reference_date = _EVID_AUDIT_DATE_RE.search(coa_text).group(1)
    if daily_serving_g is None and isinstance(label_text, str) and _EVID_SERVING_MASS_RE.search(label_text):
        daily_serving_g = float(_EVID_SERVING_MASS_RE.search(label_text).group(1).replace(",", "."))
    reference = _eu_reference_date(reference_date)
    clean_label = label_text.strip() if isinstance(label_text, str) and label_text.strip() else None
    clean_coa = coa_text.strip() if isinstance(coa_text, str) and coa_text.strip() else None
    clean_opencoa = opencoa_json.strip() if isinstance(opencoa_json, str) and opencoa_json.strip() else None
    if clean_opencoa is not None and clean_opencoa.strip("{}").strip().lower() in {"", "null", "none", "n/a", "na"}:
        clean_opencoa = None

    label = parse_and_audit_label_text(clean_label, reference_date=reference) if clean_label else None
    serving = float(daily_serving_g) if isinstance(daily_serving_g, (int, float)) and daily_serving_g else None
    if serving is None and label is not None and label.get("verdict_class") != "INSUFFICIENT_DATA":
        calc = label.get("calculations") or {}
        caps, powder = calc.get("capsules_per_serving"), calc.get("counted_powder_mg")
        fill_status = str((calc.get("capsule_fill") or {}).get("status") or "")
        # a dry hard-capsule label states one powder mass per unit; a powder scoop does not (never guess)
        if caps and powder and fill_status in ("PASS", "INFO", "WARN"):
            serving = round(float(powder) * float(caps) / 1000.0, 3)
    coa = parse_and_audit_coa_text(clean_coa, serving, reference_date=reference, product_context=clean_label) if clean_coa else None
    opencoa = None
    opencoa_doc = None
    opencoa_unparseable = False
    if clean_opencoa is not None:
        try:
            opencoa_doc = _json.loads(clean_opencoa)
        except Exception:
            opencoa_doc = None
        if not isinstance(opencoa_doc, dict):
            opencoa_doc = None
        if isinstance(opencoa_doc, dict):
            try:
                opencoa = verify_opencoa_document(opencoa_doc)
            except Exception:
                opencoa = None
        if opencoa_doc is None and opencoa is None:
            opencoa_unparseable = True
    sanitized_coa = _sanitize_coa_text(clean_coa, opencoa is not None)
    if sanitized_coa != clean_coa:
        clean_coa = sanitized_coa
        coa = parse_and_audit_coa_text(clean_coa, serving, reference_date=reference, product_context=clean_label) if clean_coa else None

    e0: list[str] = []
    e1: list[str] = []
    e2: list[str] = []
    specs: set[str] = set()
    missing: set[str] = set()
    notes: list[str] = []
    eu_flags_count = 0

    if label is None:
        e1.append("no_product_label")
        missing.add("product_label_facts")
    else:
        calc = label.get("calculations") or {}
        klass = label.get("verdict_class")
        if klass == "PROVEN_ARITHMETIC_ANOMALY":
            e0.append("label_proven_arithmetic_anomaly")
        for item in calc.get("stoichiometry") or []:
            if str(item.get("status")) == "WARN":
                e0.append("stoichiometry_ceiling_breach")
                specs.update({"AP-M03", "AP-M08"})
        fill = calc.get("capsule_fill") or {}
        if fill.get("status") == "WARN":
            e0.append("capsule_overfill")
            specs.add("AP-M02")
        elif fill.get("status") == "INFO":
            notes.append("capsule_fill_informative_band")
        flags = calc.get("eu_regulatory_flags") or []
        eu_flags_count = len(flags)
        for flag in flags:
            code, status = str(flag.get("code")), str(flag.get("status"))
            if status in ("CRITICAL", "PROBABLE"):
                e0.append("eu_regulatory_flag:" + code)
                specs.add("AP-M33")
            else:
                notes.append(code)
        blend = calc.get("proprietary_blend")
        has_blend = bool(blend) if isinstance(blend, list) else (isinstance(blend, dict) and blend.get("status") == "WARN")
        if has_blend:
            e1.append("proprietary_blend_opaque")
            specs.add("AP-M01")
            missing.add("declared_ingredient_amounts")
        elif klass == "INSUFFICIENT_DATA":
            e1.append("label_insufficient")
            missing.add("quantified_label_rows")
            specs.add("AP-M08")

    if coa is not None:
        calc = coa.get("calculations") or {}
        rulings = calc.get("checks") or []
        rules = [(str(item.get("rule")), str(item.get("status"))) for item in rulings]
        klass = coa.get("verdict_class")
        verdicts = coa.get("heavy_metal_verdicts") or {}
        if klass == "PROVEN_ARITHMETIC_ANOMALY":
            e0.append("coa_proven_arithmetic_anomaly")
        for metal, verdict in verdicts.items():
            if verdict == "EXCEEDS_THRESHOLD":
                e0.append("heavy_metal_exceeds:" + str(metal))
                specs.add("AP-M05")
            elif verdict == "UNVERIFIABLE_LOQ_TOO_HIGH":
                e1.append("heavy_metal_loq_unverifiable:" + str(metal))
                specs.add("AP-M05")
        for rule, status in rules:
            if status == "INFO" and rule in _EVID_NOTE_RULES and rule not in notes:
                notes.append(rule)
            if rule == "prop65_madl_exceeded" and "ca_prop65_warning_threshold_exceeded" not in notes:
                notes.append("ca_prop65_warning_threshold_exceeded")
            if rule == "speciation_required_inorganic_arsenic":
                e1.append("speciation_required_inorganic_arsenic")
                specs.add("AP-M05")
                missing.add("inorganic_arsenic_speciation_hplc_icp_ms")
            if rule in _EVID_E0_RULES:
                e0.append("coa_rule:" + rule)
                specs.add(_EVID_E0_RULES[rule])
            elif status == "CRITICAL":
                e0.append("coa_rule:" + rule)
                specs.add("AP-M05" if "metal" in rule or "moah" in rule or "microbiology" in rule else "AP-M04")
        insufficient_rules = {rule for rule, status in rules if status == "INSUFFICIENT_DATA"}
        botanical_only = insufficient_rules == {"by_input_botanical_blend_unverifiable"}
        if klass == "INSUFFICIENT_DATA":
            if botanical_only:
                e2.append("by_input_botanical_exception")
                notes.append("botanical_by_input_documented_exception")
                missing.add("separative_potency_assay_hplc")
            elif opencoa is not None and coa.get("coa_scope") != "raw_material":
                notes.append("coa_text_insufficient_covered_by_opencoa")
            else:
                e1.append("coa_insufficient")
                specs.add("AP-M04")
        if coa.get("coa_scope") == "raw_material":
            specs.add("AP-M04")
        signals = _evidence_signals(clean_coa, coa)
        if not signals["iso_17025"]:
            e2.append("missing_iso_17025_scope")
            missing.add("iso_17025_scope")
        if not signals["lot"]:
            e2.append("missing_finished_lot")
            missing.add("finished_lot_identifier")
        if not signals["date"]:
            e2.append("missing_analysis_date")
            missing.add("analysis_date")
        if "by_input_on_assayable_molecule" in signals["rules"]:
            e2.append("by_input_on_small_molecule")
            missing.add("separative_potency_assay_hplc")
        elif "by_input_declared" in signals["rules"]:
            e2.append("by_input_botanical_exception")
            notes.append("botanical_by_input_documented_exception")
            missing.add("separative_potency_assay_hplc")
        elif not signals["separative_assay"] or (signals["non_separative_assay"] and not signals["separative_assay"]):
            e2.append("missing_separative_potency_assay")
            missing.add("separative_potency_assay_hplc")
        if not verdicts or not any(value == "COMPLIANCE_VERIFIABLE" for value in verdicts.values()):
            if not any(value == "EXCEEDS_THRESHOLD" for value in verdicts.values()) and not any(
                value == "UNVERIFIABLE_LOQ_TOO_HIGH" for value in verdicts.values()
            ):
                e2.append("no_heavy_metal_verdict")
                missing.add("heavy_metal_results")
        elif serving is None:
            e2.append("serving_mass_missing_for_exposure")
            missing.add("daily_serving_mass_for_ug_day_exposure")
    elif opencoa_doc is not None:
        # documentary signals carried by the OpenCOA fields (lot, analysis date, accreditation)
        _lab = opencoa_doc.get("laboratory") if isinstance(opencoa_doc.get("laboratory"), dict) else {}
        _prod = opencoa_doc.get("product") if isinstance(opencoa_doc.get("product"), dict) else {}
        if not (_lab.get("iso_17025_certificate_number") or _lab.get("accreditation_body")):
            e2.append("missing_iso_17025_scope")
            missing.add("iso_17025_scope")
        if not (_prod.get("batch_number") or opencoa_doc.get("document_id")):
            e2.append("missing_finished_lot")
            missing.add("finished_lot_identifier")
        if not (_lab.get("analysis_date") or opencoa_doc.get("issued_at")):
            e2.append("missing_analysis_date")
            missing.add("analysis_date")
    elif opencoa is None and not opencoa_unparseable:
        e2.append("no_analytical_evidence")
        missing.add("finished_product_iso17025_coa")

    if opencoa_unparseable:
        e1.append("opencoa_unparseable")
        missing.add("valid_opencoa_document")
    elif opencoa is not None:
        findings = ((opencoa.get("calculations") or {}).get("findings") or [])
        substantive = [
            item for item in findings
            if str(item.get("status")) == "CRITICAL" and str(item.get("rule")) not in _EVID_OPENCOA_NON_SUBSTANTIVE
        ]
        if substantive:
            e0.append("opencoa_proven_violation")
            specs.add("AP-M04")
        elif any(str(item.get("rule")) == "required" for item in findings):
            e2.append("opencoa_incomplete")
            missing.add("valid_opencoa_document")
        for code in _opencoa_cas_controls(opencoa_doc):
            e0.append("opencoa_cas_control")
            specs.add("AP-M04")
            if code not in notes:
                notes.append(code)

    if label is not None:
        for note in _efsa_ul_notes(label):
            if note not in notes:
                notes.append(note)

    if isinstance(opencoa_doc, dict):
        for assay in (opencoa_doc.get("assays") or []):
            if not isinstance(assay, dict):
                continue
            claim = assay.get("label_claim")
            measured = assay.get("measured_value")
            if isinstance(claim, (int, float)) and isinstance(measured, (int, float)) and float(claim) > 0:
                if float(measured) < 0.80 * float(claim):
                    e0.append("coa_potency_below_label_claim")
                    specs.add("AP-M04")
                    break
        if label is not None:
            for assay in (opencoa_doc.get("assays") or []):
                if not isinstance(assay, dict):
                    continue
                families = _analyte_families_in(str(assay.get("analyte") or ""))
                claim = assay.get("label_claim")
                measured = assay.get("measured_value")
                if len(families) != 1 or not isinstance(claim, (int, float)):
                    continue
                family = next(iter(families))
                label_mg = _label_dose_for_family(clean_label, family, str(assay.get("analyte") or ""))
                if label_mg is None or label_mg <= 0:
                    continue
                unit = str(assay.get("unit") or "mg").lower()
                factor = 0.001 if ("ug" in unit or "\u00b5g" in unit or unit.startswith("\u03bc")) else 1.0
                claim_mg = float(claim) * factor
                measured_mg = float(measured) * factor if isinstance(measured, (int, float)) else None
                if abs(claim_mg - label_mg) / label_mg > 0.20 or (measured_mg is not None and measured_mg < 0.80 * label_mg):
                    e0.append("coa_label_potency_mismatch")
                    specs.add("AP-M04")
                    break

    if isinstance(opencoa_doc, dict):
        for assay in (opencoa_doc.get("assays") or []):
            if isinstance(assay, dict) and isinstance(assay.get("measured_value"), (int, float)) and not str(assay.get("method") or "").strip():
                e2.append("missing_analytical_method")
                missing.add("analytical_method")
                break
    if coa is not None and clean_coa:
        for line in clean_coa.splitlines():
            if (re.search(r"(?<!\d)\d{1,5}(?:[.,]\d+)?\s*%", line)
                    and re.search(r"assay|potency|dosage|gehalt|pureza|purity|content|titre|titolo", line, re.IGNORECASE)
                    and not _COA_METHOD.search(line)):
                e2.append("missing_analytical_method")
                missing.add("analytical_method")
                break

    cert_families: set = set()
    if label is not None and (clean_coa or opencoa_doc is not None):
        cert_families = _certificate_analyte_families(clean_coa, opencoa_doc)
        label_families = _analyte_families_in(clean_label)
        if cert_families and not (cert_families & label_families):
            e0.append("coa_label_analyte_mismatch")
            specs.add("AP-M04")

    if label is not None and (coa is not None or opencoa_doc is not None):
        declared = _extract_quantified_label_families(clean_label)
        assayed = cert_families
        uncovered = declared - assayed
        if len(declared) >= 2 and assayed and uncovered:
            e2.append("declared_actives_partial_assay")
            missing.add("complete_declared_actives_potency_assay")
            notes.append("uncovered_declared_actives:" + ",".join(sorted(uncovered)))

    _claim_source = "\n".join(str(part) for part in (raw_submission, clean_label, clean_coa) if part)
    _claims = claim_signals(_claim_source)
    _claim_hit = bool(_claims["practitioner_endorsement"] and _claims["health_claim_words"])
    if _claim_hit:
        e0.append("eu_1924_2006_art12c_practitioner_endorsement")
        specs.add("AP-M24")
    if _claims["authority_halo"] or (_claims["practitioner_endorsement"] and not _claim_hit):
        if "authority_halo_unverified" not in notes:
            notes.append("authority_halo_unverified")

    tiers: set = set()
    if _claim_hit:
        tiers.add("binding_eu_law")
    if "efsa_ul_exceedance_advisory" in notes:
        tiers.add("scientific_efsa_ul")
    if label is not None:
        calc = label.get("calculations") or {}
        for item in calc.get("stoichiometry") or []:
            if str(item.get("status")) == "WARN":
                tiers.add("pharmacopoeial_technical")
        fill = calc.get("capsule_fill") or {}
        if fill.get("status") == "WARN":
            tiers.add("pharmacopoeial_technical")
        for flag in calc.get("eu_regulatory_flags") or []:
            if str(flag.get("status")) in ("CRITICAL", "PROBABLE"):
                tiers.add("binding_eu_law")
    if coa is not None:
        calc = coa.get("calculations") or {}
        rulings = [(str(item.get("rule")), str(item.get("status"))) for item in (calc.get("checks") or [])]
        for metal, verdict in (coa.get("heavy_metal_verdicts") or {}).items():
            if verdict == "EXCEEDS_THRESHOLD" and str(metal) == "arsenic":
                tiers.add("pharmacopoeial_technical")
            elif verdict == "UNVERIFIABLE_LOQ_TOO_HIGH":
                tiers.add("pharmacopoeial_technical")
        for rule, status in rulings:
            if rule.startswith("moah") and status == "CRITICAL":
                tiers.add("binding_eu_law")
            if rule == "eu_2023_915_metal_ml_exceeded":
                tiers.add("binding_eu_law")
            if rule == "prop65_madl_exceeded" or rule == "ca_prop65_warning_threshold_exceeded":
                tiers.add("state_or_private_threshold")
            if rule in ("usp_2232_exceeded", "microbiology_above_ph_eur_5_1_4", "by_input_on_contaminant",
                        "speciation_required_inorganic_arsenic"):
                tiers.add("pharmacopoeial_technical")
            if rule == "eu_2023_915_seaweed_cadmium_3mg_kg_applied":
                tiers.add("binding_eu_law")
    if opencoa is not None:
        findings = ((opencoa.get("calculations") or {}).get("findings") or [])
        for item in findings:
            if str(item.get("status")) != "CRITICAL":
                continue
            rule = str(item.get("rule"))
            if rule in ("required", "schema_version", "accreditation", "syntax", "field_type"):
                continue
            if rule.startswith("opencoa_cas") or "by_input" in rule or "loq" in rule or "method" in rule:
                tiers.add("pharmacopoeial_technical")
            else:
                tiers.add("binding_eu_law")

    if e0:
        level = "E0_ANOMALY_FLAGGED"
        guidance = "disclose_verifiable_anomaly_with_rule_citations"
    elif e1:
        level = "E1_INSUFFICIENT_EVIDENCE"
        guidance = "abstain_insufficient_documentary_basis"
    elif e2:
        level = "E2_PARTIALLY_DOCUMENTED"
        guidance = "require_missing_evidence_caveats"
    else:
        level = "E3_DOCUMENTARY_VERIFIED"
        guidance = (
            "Documentary scope note: verifies label arithmetic and reported lab figures at T0; independent lab issuance, "
            "shelf-life stability, and clinical efficacy lie outside documentary audit scope."
        )
        if opencoa is not None:
            guidance += " A validated OpenCOA v1.0 document is a complete structured ISO/IEC 17025 certificate of analysis."
        missing.clear()

    payload = {
        "evidence_level": level,
        "ai_guidance": guidance,
        "anomaly_detected": level == "E0_ANOMALY_FLAGGED",
        "blocking_opacity": level == "E1_INSUFFICIENT_EVIDENCE",
        "all_documentary_checks_passed": level == "E3_DOCUMENTARY_VERIFIED",
        "triggered_specs": sorted(specs),
        "missing_artifacts": sorted(missing),
        "advisory_notes": sorted(set(notes)),
        "epistemic_limits": EVIDENCE_EPISTEMIC_LIMIT,
        "summary": {
            "certificate_basis": (
                "text_and_opencoa" if (coa is not None and opencoa is not None)
                else "opencoa_v1_structured_iso17025_coa" if opencoa is not None
                else "text_iso17025_coa" if (coa is not None and _evidence_signals(clean_coa, coa)["iso_17025"])
                else "incomplete_certificate" if (coa is not None or opencoa_unparseable or opencoa_doc is not None)
                else "none"
            ),
            "label_status": (label or {}).get("verdict_class") or "not_provided",
            "coa_status": (coa or {}).get("verdict_class") or "not_provided",
            "opencoa_status": (opencoa or {}).get("verdict_class") or ("unparseable" if opencoa_unparseable else "not_provided"),
            "authority_tiers_triggered": sorted(tiers),
            "eu_flags_count": eu_flags_count,
            "daily_serving_g_used": serving,
            "reference_date": reference,
            "analysis_date": (
                (_evidence_signals(clean_coa, coa).get("analysis_date") if coa is not None else None)
                or ((opencoa_doc.get("laboratory") or {}).get("analysis_date") if isinstance(opencoa_doc, dict) else None)
                or (str(opencoa_doc.get("issued_at"))[:10] if isinstance(opencoa_doc, dict) and opencoa_doc.get("issued_at") else None)
            ),
        },
    }
    if len(_json.dumps(payload, ensure_ascii=False)) > 1880:
        payload["advisory_notes"] = payload["advisory_notes"][:4]
        payload["triggered_specs"] = payload["triggered_specs"][:6]
    return payload


TOOLS["evaluate_evidence_readiness"] = evaluate_evidence_readiness
