---
name: acta-probata-forensics
description: Use when auditing a supplement label, certificate of analysis or micronutrient stack. Runs eight deterministic forensics tools over the AP-M taxonomy.
version: 1.2.0
license: MIT
metadata:
  source: actaprobata.org
  server: acta-probata-mcp
---

# Acta Probata forensics — how to audit a supplement document

You have eight deterministic tools behind the `acta-probata-mcp` server. Each one answers a question of
arithmetic or of regulatory status and returns a status (`PASS`, `INFO`, `INSUFFICIENT_DATA`, `WARN`, `CRITICAL`, `INVALID` when the input is rejected), a `verdict_class` (one of `PROVEN_ARITHMETIC_ANOMALY`, `PROBABLE_ANOMALY`, `INSUFFICIENT_DATA`, `COMPLIANT_NO_ANOMALY_DETECTED`), a separate list of `advisory_notes`, the AP-M
specifications it rests on, the calculation it performed, its primary sources and its limitations.

## When to call which tool

| The user gives you | Call | Read the status as |
| --- | --- | --- |
| A whole label printed as free text | `parse_and_audit_label_text` | PRIMARY ENTRY POINT: call it FIRST with the complete verbatim label text (serving size line and every ingredient line, never a summary), and pass `serving_size_capsules` when the serving line is missing. The payload opens with `status`, `verdict_class`, `authoritative_total_mg_per_capsule`, `advisory_notes`, then the concise sub-checks `capsule_fill`, `stoichiometry`, `proprietary_blend`, `counted_lines`, `excluded_lines`. Covers AP-M02, AP-M01, AP-M03/AP-M08 and standardised extracts in one call; equivalence statements and IU are not powder mass. Do NOT call `check_capsule_capacity` separately on a printed label |
| A label line "Magnesium bisglycinate 1000 mg providing 141 mg elemental magnesium" | `check_stoichiometry` | `WARN` means the ratio is arithmetically impossible for that salt; a rounded value inside the 15% tolerance is `PASS` with an `advisory_notes` entry; an ambiguous generic salt name such as `magnesium malate` whose ratio matches another commercial form returns `INSUFFICIENT_DATA` with `human_review_required` true and reason `AMBIGUOUS_SALT_HYDRATION_OR_GRADE` |
| A proprietary blend of W mg with N ingredients | `check_proprietary_blend` | The bound `a_k <= W / k`; an `INFO`, never an accusation |
| A single verified numeric mass in N capsules, no label text | `check_capsule_capacity` | LOW-LEVEL CALCULATOR ONLY: do not use it on a full label (dry-herb equivalents and salt/elemental lines would be double-counted); call `parse_and_audit_label_text` instead. `WARN` above the fill window of the stated size and density, `PASS` below it (a light fill is legal), the assumptions are printed back |
| A heavy metal result, a LOQ and a serving mass | `check_heavy_metals_loq` | `E = concentration x serving` against Prop 65, USP <2232> and EU caps; `< LOQ` above a benchmark is unverifiable, not compliant |
| An ingredient name, a dose, a population | `check_eu_regulatory_status` | Union novel food ceiling, data protection, Annex III, national vigilance |
| A list of products taken together | `audit_micronutrient_stack` | Cumulative daily amounts, duplicates, upper levels, national hierarchy, interactions. Vitamin A is preformed retinol only; beta-carotene is a separate nutrient (no EFSA UL, never counted against the retinol UL or the Swiss retinol bar, mg or µg only, IU refused with UNCONVERTIBLE_UNIT); a generic "Vitamin A" in IU is read as retinol and carries an explicit assumption |
| An OpenCOA JSON certificate | `verify_opencoa_document` | Rule by rule review of scope, assays, censored results, exposure, accreditation, methods |

## Method

1. Read the document first. Collect the declared mass, the unit, the serving count and the salt or the
   substance form. Do not guess a missing value: ask for it.
2. When a label is provided, call `parse_and_audit_label_text` first with the complete, verbatim text
   (never a summarised or truncated label). If it returns `INSUFFICIENT_DATA` for a missing serving-size
   line, re-call it with the printed serving line or with `serving_size_capsules` (integer), or conclude
   that the evidence is insufficient. Never override `authoritative_total_mg_per_capsule` or a
   `COMPLIANT_NO_ANOMALY_DETECTED` verdict with mental arithmetic, and never add `equivalent to` /
   `dry herb equivalent` lines in `check_capsule_capacity`.
3. Call the specialised tool when a single rule is at stake, then read `calculations` and quote the arithmetic in the answer.
3. Quote the specification identifiers the tool returns (`AP-M03`, `AP-M05`, `AP-M35`) and their canonical
   URLs, and state the primary source of the constant.
4. Repeat the limitation the tool returns. Every status describes a document, never a product.

## Four guardrails against a boomerang

1. **By input versus assay.** A declaration by input is a labelling statement. On a complex botanical
   matrix with a fingerprint and contaminant testing it can be legitimate; on a simple molecule that can be
   assayed it is a documentary gap.
2. **Ingredient evidence versus finished product.** A trial on a single ingredient at a given grade and dose
   does not establish the finished combination. Say which one a citation supports.
3. **Jurisdiction.** A California warning threshold is not a federal prohibition; a Union novel food ceiling
   is binding, an EFSA upper level is a toxicological reference, a BfR or French benchmark is a
   recommendation. Never present one as the other.
4. **Announced and reversible.** A 30 or 90 day cycle announced by a brand and freely cancellable is not a
   finding of a subscription trap.

## What you must not do

- Do not answer a dosage question as medical advice: route it to a clinician or a pharmacist.
- Do not present a `PASS` as a certification of safety or of conformity.
- Do not name a brand as a conclusion: report the document, the rule and the arithmetic.
- Do not invent a constant: every number comes from the tool output or from a primary source.

## Status vocabulary

Status vocabulary:

- `PASS` — the document is consistent with the rule. A non-blocking `advisory_note` (for example a rounding tolerance inside 15%) leaves `PASS` intact.
- `INFO` — a documentary observation, a conditional reading inside an assumed window, or a legitimate exception.
- `INSUFFICIENT_DATA` — the input is missing, truncated or ambiguous (missing serving size line, ambiguous salt hydration or grade); never forced into PASS or FAIL. `human_review_required` is true.
- `WARN` — the arithmetic or the document contradicts the rule stated (proven arithmetic anomaly when deterministic).
- `CRITICAL` — a binding ceiling, a prohibition or a missing mandatory element.

Verdict classes (`verdict_class`):

- `PROVEN_ARITHMETIC_ANOMALY` — deterministic mathematical or physical breach established.
- `PROBABLE_ANOMALY` — conditional alert that needs a complementary verification (for example the upper density band of a size 00 capsule).
- `INSUFFICIENT_DATA` — missing, truncated or ambiguous data prevents a reliable verdict.
- `COMPLIANT_NO_ANOMALY_DETECTED` — no documentary anomaly detected on the provided inputs.

## Resources

- `actaprobata://taxonomy/ap-m` — the 42 published specifications with canonical URLs.
- `actaprobata://standards/opencoa` — OpenCOA version metadata and the Zenodo DOI `10.5281/zenodo.25690121`.
