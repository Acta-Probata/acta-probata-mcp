# Changelog

All notable changes to `acta-probata-mcp`. Dates are UTC.

## [2.2.1] - 2026-12-29

- Regulatory citation correction: the magnesium L-threonate novel-food authorisation is Commission Implementing
  Regulation (EU) 2024/2694 of 17 October 2024 (maximum 250 mg/day of magnesium; the core table carried an
  incorrect regulation number).
- Certificate analysis date: European laboratory date formats DD.MM.YYYY (Datum, Pruefdatum, Ausstellungsdatum,
  Report Date) and DD/MM/YYYY (Date d'analyse) are recognised with a strict calendar check and normalised to ISO
  YYYY-MM-DD, exposed as summary.analysis_date in evaluate_evidence_readiness (Python and JavaScript parity).
- Canonical vectors: 58 (0 divergence Python to JavaScript).

## [2.2.0] - 2026-12-28

- 11th tool `evaluate_evidence_readiness`, listed first, accepting `raw_submission` verbatim (label text, CoA text
  and OpenCOA JSON split and audited in one call); deterministic epistemic states E0 to E3 with `ai_guidance`.
- Four-authority hierarchy (AP-M35) exposed as `authority_tiers_triggered`: `binding_eu_law`,
  `pharmacopoeial_technical`, `scientific_efsa_ul`, `state_or_private_threshold`.
- Label to certificate cross-check: analyte families, quantitative potency and label-claim consistency, complete
  multi-active coverage, CAS RN format, checksum and family controls (AP-M04).
- Regulation (EC) No 1924/2006 Article 12(c) practitioner endorsement detector (`eu_1924_2006_art12c_practitioner_endorsement`,
  binding_eu_law) and the non-blocking `authority_halo_unverified` advisory citing FTC 16 CFR Part 255 (AP-M24);
  standard medical disclaimers are stripped before matching.
- Capsule load deduplication when an elemental mineral line sits inside a salt line of the same mineral (AP-M02);
  worst-case-wins merging of repeated heavy-metal results (AP-M05), seaweed cadmium at 3.0 mg/kg, inorganic arsenic
  speciation requirement, California Prop 65 isolated as a state-level warning threshold that never raises E0.
- ReDoS hardening: bounded linear scientific-notation patterns, compiled pattern cache and literal keyword
  prefilters; worst case at 20 kB adversarial inputs measured at 8.6 to 12.9 ms CPU across the frozen suite.
- 56 canonical vectors with 0 divergence between the Python and JavaScript engines, plus the 12 adversarial
  regulatory cases T01 to T10.

## [2.1.1] - 2026-12-28

- Replaces the frozen regulatory clock with the system date (MOAH applies from 2027-01-01, beta-NMN from 2027-01-04,
  the monacolin transitional period ends 2027-12-29), accepts up to two serving-size adjectives before the form
  (`1 White Caplets`), and aligns the Python and JavaScript engines on abstained labels and on an explicit
  `Serving size:` line. Archived H2-R2 blind scores stay those of 2.1.0.
