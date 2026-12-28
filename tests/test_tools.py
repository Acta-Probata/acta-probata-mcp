
import json

import pytest

from acta_probata_mcp.constants import GENERIC_VITAMIN_A_IU_NOTE
from acta_probata_mcp.tools import (
    TOOLS,
    audit_micronutrient_stack,
    check_capsule_capacity,
    check_eu_regulatory_status,
    check_heavy_metals_loq,
    check_proprietary_blend,
    check_stoichiometry,
    parse_and_audit_label_text,
    verify_opencoa_document,
)


def test_eleven_tools_are_exported():
    assert sorted(TOOLS) == [
        "audit_micronutrient_stack",
        "check_capsule_capacity",
        "check_eu_health_claim",
        "check_eu_regulatory_status",
        "check_heavy_metals_loq",
        "check_proprietary_blend",
        "check_stoichiometry",
        "evaluate_evidence_readiness",
        "parse_and_audit_coa_text",
        "parse_and_audit_label_text",
        "verify_opencoa_document",
    ]


def test_every_answer_carries_the_envelope():
    for name, func in TOOLS.items():
        assert callable(func), name


# --- stoichiometry -------------------------------------------------------


def test_magnesium_bisglycinate_at_the_ceiling_passes():
    result = check_stoichiometry("magnesium bisglycinate", 1000, 141.0)
    assert result["status"] == "PASS"
    assert result["calculations"]["observed_percent"] == 14.1
    assert result["calculations"]["theoretical_max_mg"] == 141.0
    assert "AP-M08" in result["ap_codes"]


def test_magnesium_bisglycinate_rounding_band_stays_pass_with_an_advisory_note():
    rounded = check_stoichiometry("magnesium bisglycinate", 1000, 148.0)
    assert rounded["status"] == "PASS"
    assert rounded["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    assert rounded["advisory_notes"] and "tolerance" in rounded["advisory_notes"][0]
    glycinate = check_stoichiometry("magnesium glycinate", 1000, 150.0)
    assert glycinate["status"] == "PASS"
    assert glycinate["advisory_notes"]


def test_magnesium_bisglycinate_above_fifteen_percent_is_warn():
    result = check_stoichiometry("magnesium bisglycinate", 1000, 160.0)
    assert result["status"] == "WARN"
    assert "AP-M03" in result["ap_codes"]


def test_ambiguous_generic_malate_needs_human_review_and_named_di_magnesium_is_accepted():
    for elemental in (160, 200, 220, 225):
        ambiguous = check_stoichiometry("magnesium malate", 1000, elemental)
        assert ambiguous["status"] == "INSUFFICIENT_DATA", elemental
        assert ambiguous["verdict_class"] == "INSUFFICIENT_DATA"
        assert ambiguous["human_review_required"] is True
        assert ambiguous["reason"] == "AMBIGUOUS_SALT_HYDRATION_OR_GRADE"
        assert "di-magnesium malate" in ambiguous["calculations"]["reading"].lower()
    explicit = check_stoichiometry("di-magnesium malate", 1000, 220.0)
    assert explicit["status"] == "PASS"
    assert explicit["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    band = check_stoichiometry("di-magnesium malate", 1000, 225.0)
    assert band["status"] == "PASS" and band["advisory_notes"]
    assert check_stoichiometry("di-magnesium malate", 1000, 250.0)["status"] == "WARN"
    assert check_stoichiometry("di-magnesium malate", 1000, 250.0)["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    # above every malate form: proven impossibility, not ambiguity
    assert check_stoichiometry("magnesium malate", 1000, 250.0)["status"] == "WARN"


def test_zinc_gluconate_and_unknown_salt():
    assert check_stoichiometry("zinc gluconate", 500, 71.75)["status"] == "PASS"
    assert check_stoichiometry("zinc gluconate", 500, 90.0)["status"] == "WARN"
    unknown = check_stoichiometry("magic chelate", 500, 50.0)
    assert unknown["status"] == "INSUFFICIENT_DATA"
    assert unknown["verdict_class"] == "INSUFFICIENT_DATA"
    assert unknown["human_review_required"] is True
    assert unknown["reason"] == "UNIDENTIFIED_SALT_OR_GRADE"
    assert unknown["calculations"]["salt_resolved"] is None


def test_stoichiometry_rejects_a_zero_compound_mass():
    assert check_stoichiometry("magnesium bisglycinate", 0, 141.0)["status"] == "INFO"


# --- proprietary blend ---------------------------------------------------


def test_blend_bound_is_total_over_rank():
    result = check_proprietary_blend(1000, 5, 3)
    assert result["status"] == "INFO"
    assert result["calculations"]["target_max_mg"] == 333.33
    bounds = check_proprietary_blend(1000, 5)["calculations"]["bounds"]
    assert [entry["max_mg"] for entry in bounds] == [1000.0, 500.0, 333.33, 250.0, 200.0]


def test_blend_bound_on_a_single_ingredient():
    assert check_proprietary_blend(500, 1, 1)["calculations"]["target_max_mg"] == 500.0


# --- capsule capacity ----------------------------------------------------


def test_capsule_window_for_size_00_standard():
    result = check_capsule_capacity(700, 1)
    assert result["calculations"]["window_min_mg"] == 522.5
    assert result["calculations"]["window_max_mg"] == 760.0
    assert result["status"] == "INFO"
    assert "AP-M02" in result["ap_codes"]


def test_capsule_verdicts_follow_size_and_density():
    assert check_capsule_capacity(960, 1)["status"] == "WARN"
    assert check_capsule_capacity(960, 1, capsule_size="000")["calculations"]["window_max_mg"] == 1096.0
    assert check_capsule_capacity(960, 1, capsule_size="000")["status"] == "INFO"
    assert check_capsule_capacity(850, 1, density_profile="dense_mineral")["status"] == "INFO"
    assert check_capsule_capacity(850, 1)["status"] == "WARN"
    assert check_capsule_capacity(400, 1)["status"] == "PASS"


def test_softgel_tablet_powder_and_gummy_never_warn():
    for form in ("softgel", "tablet", "powder", "gummy", "liquid"):
        result = check_capsule_capacity(2000, 1, dosage_form=form)
        assert result["status"] == "INFO"
        assert result["calculations"]["applicable"] is False


# --- heavy metals and LOQ ------------------------------------------------


def test_exposure_is_loq_times_serving():
    result = check_heavy_metals_loq("lead", 2, 0.05, below_loq=True)
    assert result["calculations"]["exposure_ug_per_day"] == 0.1
    assert result["status"] == "PASS"


def test_censored_result_above_a_benchmark_is_unverifiable():
    result = check_heavy_metals_loq("lead", 20, 0.05, below_loq=True)
    assert result["calculations"]["exposure_ug_per_day"] == 1.0
    assert result["status"] == "WARN"
    verdicts = [row["verdict"] for row in result["calculations"]["benchmarks"]]
    assert "UNVERIFIABLE_LOQ_TOO_HIGH" in verdicts


def test_below_loq_encoded_as_zero_is_flagged():
    result = check_heavy_metals_loq("lead", 2, 0.05, result_mg_kg=0, below_loq=True)
    assert "WARN" in result["calculations"]["censored_encoding"]


def test_quantified_exceedance_and_eu_cap():
    result = check_heavy_metals_loq("cadmium", 5, 0.01, result_mg_kg=1.2)
    assert result["calculations"]["exposure_ug_per_day"] == 6.0
    assert result["status"] == "WARN"
    assert result["calculations"]["eu_concentration_cap_mg_per_kg"] == 1.0
    algae = check_heavy_metals_loq("cadmium", 5, 0.01, result_mg_kg=1.2, matrix_type="algae")
    assert algae["calculations"]["eu_concentration_cap_mg_per_kg"] == 3.0


def test_prop65_is_described_as_a_warning_threshold():
    result = check_heavy_metals_loq("lead", 1, 0.1, result_mg_kg=0.2)
    text = " ".join(result["evidence_basis"])
    assert "Proposition 65" in text
    assert "warning threshold" in text


def test_moah_returns_the_two_dates():
    result = check_heavy_metals_loq("moah", 2, 0.05)
    assert result["ap_codes"] == ["AP-M13"]
    assert result["calculations"]["eu_maximum_levels"]["2030-01-01"] == 5.0


# --- EU regulatory status ------------------------------------------------


def test_beta_nmn_ceiling_and_data_protection():
    within = check_eu_regulatory_status("beta-NMN", 300)
    assert within["status"] == "PASS"
    over = check_eu_regulatory_status("beta-NMN", 400)
    assert over["status"] == "CRITICAL"
    generic = check_eu_regulatory_status("beta-NMN", 300, supply_chain_authorized=False)
    assert generic["status"] == "CRITICAL"
    assert generic["calculations"]["data_protection_until"] == "2032-01-04"
    assert "Article 26" in generic["calculations"]["reading"]


def test_nr_cl_pregnancy_ceiling():
    assert check_eu_regulatory_status("NR chloride", 300, population="pregnancy")["status"] == "CRITICAL"
    assert check_eu_regulatory_status("NR chloride", 200, population="pregnancy")["status"] == "PASS"


def test_unauthorised_molecules_are_critical():
    for name in ("Urolithin A", "Fisetin", "Pterostilbene", "NR hydrogen malate"):
        assert check_eu_regulatory_status(name, 100)["status"] == "CRITICAL"


def test_monacolin_egcg_and_vigilance():
    assert check_eu_regulatory_status("monacolin K", 3)["status"] == "CRITICAL"
    assert check_eu_regulatory_status("EGCG", 500)["status"] == "PASS"
    assert check_eu_regulatory_status("EGCG", 900)["status"] == "CRITICAL"
    ash = check_eu_regulatory_status("Ashwagandha extract", 300)
    assert ash["status"] == "INFO"
    assert "vigilance" in ash["calculations"]["reading"]


def test_nutrient_without_upper_level_is_info():
    result = check_eu_regulatory_status("Vitamin B12", 1000)
    assert result["status"] == "INFO"
    assert "no efsa tolerable upper intake level" in result["calculations"]["reading"].lower()


# --- micronutrient stack ------------------------------------------------


def test_stack_sums_and_converts_iu():
    result = audit_micronutrient_stack(
        [{"name": "Vitamin D3", "dose": 2000, "unit": "IU"}, {"name": "Vitamin D", "dose": 50, "unit": "mcg"}]
    )
    assert result["calculations"]["totals"]["vitamin_d"] == 100.0
    assert result["status"] == "PASS"


def test_stack_above_the_efsa_upper_level_is_warn():
    result = audit_micronutrient_stack([{"name": "Vitamin B6", "dose": 50, "unit": "mg"}])
    assert result["status"] == "WARN"
    assert result["calculations"]["comparisons"]["vitamin_b6"]["verdict"] == "EXCEEDS_EFSA_TOXICOLOGICAL_UL"


def test_stack_detects_silent_duplicates():
    result = audit_micronutrient_stack(
        [{"name": "Zinc bisglycinate", "dose": 15, "unit": "mg"}, {"name": "Zinc", "dose": 10, "unit": "mg"}]
    )
    assert "zinc" in result["calculations"]["duplicates"]
    assert result["calculations"]["totals"]["zinc"] == 25.0


def test_stack_applies_the_national_hierarchy():
    lux = audit_micronutrient_stack([{"name": "Zinc", "dose": 20, "unit": "mg"}], jurisdiction="LU")
    assert lux["calculations"]["comparisons"]["zinc"]["national_verdict"] == "EXCEEDS_BINDING_STATUTORY_CAP"
    fr = audit_micronutrient_stack([{"name": "Vitamin D", "dose": 60, "unit": "mcg"}], jurisdiction="FR")
    assert fr["calculations"]["comparisons"]["vitamin_d"]["national_verdict"] == "EXCEEDS_NON_BINDING_ADVISORY"
    assert fr["calculations"]["comparisons"]["vitamin_d"]["national_binding"] is False


def test_stack_interactions():
    zinc = audit_micronutrient_stack([{"name": "Zinc", "dose": 30, "unit": "mg"}])
    assert any("copper" in text for text in zinc["calculations"]["interactions"])
    iron = audit_micronutrient_stack([{"name": "Iron", "dose": 18, "unit": "mg"}, {"name": "Calcium", "dose": 500, "unit": "mg"}])
    assert any("Iron and calcium" in text for text in iron["calculations"]["interactions"])


def test_stack_limits_and_empty_input():
    assert audit_micronutrient_stack([])["status"] == "INFO"
    many = [{"name": "Zinc", "dose": 1, "unit": "mg"} for _ in range(13)]
    assert audit_micronutrient_stack(many)["status"] == "INFO"


# --- OpenCOA verification -------------------------------------------------


def _document(**overrides):
    document = {
        "schema_version": "1.0.0",
        "document_id": "EX-COA-2026-0001",
        "scope": "finished_product",
        "product": {"name": "Example Formula", "batch_number": "EX-2026-0001", "serving_size_g": 2.0},
        "laboratory": {
            "name": "Example Analytical Laboratory",
            "iso_17025_certificate_number": "EX-0000-25",
            "matrix_method_in_scope": True,
            "accreditation_scope_url": "https://example-accreditation.example/scope/EX-0000-25",
        },
        "assays": [{"analyte": "Vitamin C (L-ascorbic acid)", "method": "HPLC-UV", "by_input_only": False}],
        "contaminants": {
            "lead": {"value": 0.02, "qualifier": "=", "loq": 0.01, "below_loq": False},
            "cadmium": {"value": None, "qualifier": "<LOQ", "loq": 0.01, "below_loq": True},
        },
    }
    document.update(overrides)
    return document


def test_compliant_document_passes():
    result = verify_opencoa_document(_document())
    assert result["status"] == "PASS"
    assert result["calculations"]["counts"]["CRITICAL"] == 0


def test_missing_required_field_is_critical():
    document = _document()
    del document["schema_version"]
    assert verify_opencoa_document(document)["status"] == "CRITICAL"


def test_raw_material_scope_is_info():
    result = verify_opencoa_document(_document(scope="raw_material"))
    assert result["status"] == "INFO"
    assert any(finding["rule"] == "scope" for finding in result["calculations"]["findings"])


def test_censored_zero_is_warned():
    document = _document()
    document["contaminants"]["cadmium"] = {"value": 0, "qualifier": "<LOQ", "loq": 0.01, "below_loq": True}
    result = verify_opencoa_document(document)
    assert result["status"] == "WARN"
    assert any(finding["rule"] == "censored" for finding in result["calculations"]["findings"])


def test_exposure_above_a_benchmark_is_warned():
    document = _document()
    document["product"]["serving_size_g"] = 20.0
    document["contaminants"]["lead"] = {"value": None, "qualifier": "<LOQ", "loq": 0.05, "below_loq": True}
    result = verify_opencoa_document(document)
    assert any(finding["rule"] == "exposure" for finding in result["calculations"]["findings"])


def test_by_input_on_a_simple_molecule_is_warned():
    document = _document()
    document["assays"] = [{"analyte": "Vitamin C", "method": "By input", "by_input_only": True}]
    assert verify_opencoa_document(document)["status"] == "WARN"


def test_aoac_995_16_on_a_fungus_is_warned():
    document = _document()
    document["assays"] = [{"analyte": "Beta-glucan (fungal)", "method": "AOAC 995.16", "by_input_only": False}]
    result = verify_opencoa_document(document)
    assert any(finding["rule"] == "method" for finding in result["calculations"]["findings"])


def test_uv_vis_on_beta_nmn_is_warned():
    document = _document()
    document["assays"] = [{"analyte": "beta-NMN", "method": "UV-Vis 260 nm", "by_input_only": False}]
    assert verify_opencoa_document(document)["status"] == "WARN"


def test_p_anisidine_on_a_flavoured_oil_is_warned():
    document = _document(oils={"matrix": "lemon-flavoured oil", "p_anisidine_value": 12.0})
    result = verify_opencoa_document(document)
    assert any(finding["rule"] == "pav" for finding in result["calculations"]["findings"])


def test_missing_accreditation_number_is_warned():
    document = _document()
    del document["laboratory"]["iso_17025_certificate_number"]
    result = verify_opencoa_document(document)
    assert any(finding["rule"] == "accreditation" and finding["status"] == "WARN" for finding in result["calculations"]["findings"])


def test_scope_undeclared_is_informational():
    document = _document()
    del document["laboratory"]["matrix_method_in_scope"]
    result = verify_opencoa_document(document)
    assert any(finding["rule"] == "accreditation" and finding["status"] == "INFO" for finding in result["calculations"]["findings"])


# ---------------------------------------------------------------------------
# Input validation parity with the browser engines (v1.1.4 hardening)
# ---------------------------------------------------------------------------


def test_stack_missing_unit_is_rejected_not_read_as_mg():
    result = audit_micronutrient_stack([{"name": "Vitamin D3", "dose": 1000}])
    assert result["status"] == "INVALID"
    codes = [error["code"] for error in result["calculations"]["validation_errors"]]
    assert codes == ["MISSING_UNIT"]
    assert result["calculations"]["totals"] == {}


def test_stack_negative_dose_is_rejected():
    result = audit_micronutrient_stack([{"name": "Zinc", "dose": -25, "unit": "mg"}])
    assert result["status"] == "INVALID"
    assert result["calculations"]["validation_errors"][0]["code"] == "NEGATIVE_DOSE"
    assert "zinc" not in result["calculations"]["totals"]


def test_stack_non_finite_dose_is_rejected():
    result = audit_micronutrient_stack([{"name": "Zinc", "dose": float("nan"), "unit": "mg"}])
    assert result["status"] == "INVALID"
    assert result["calculations"]["validation_errors"][0]["code"] == "INVALID_DOSE"


def test_stack_unknown_unit_is_rejected():
    result = audit_micronutrient_stack([{"name": "Zinc", "dose": 10, "unit": "gummy"}])
    assert result["status"] == "INVALID"
    assert result["calculations"]["validation_errors"][0]["code"] == "UNKNOWN_UNIT"


def test_stack_explicit_zero_dose_is_accepted():
    result = audit_micronutrient_stack([{"name": "Vitamin C", "dose": 0, "unit": "mg"}])
    assert result["status"] == "PASS"
    assert result["calculations"]["totals"]["vitamin_c"] == 0.0
    assert result["calculations"]["validation_errors"] == []


def test_stoichiometry_negative_elemental_mass_is_invalid():
    result = check_stoichiometry("magnesium bisglycinate", 100, -5)
    assert result["status"] == "INVALID"


def test_heavy_metals_negative_result_is_invalid():
    result = check_heavy_metals_loq("lead", 2, 0.1, result_mg_kg=-1)
    assert result["status"] == "INVALID"


# ---------------------------------------------------------------------------
# 8 · Free-text label parser (parse_and_audit_label_text)
# ---------------------------------------------------------------------------

LABEL = """Serving size: 2 capsules
Magnesium bisglycinate 585 mg (providing 82.5 mg elemental magnesium)
Proprietary Blend 900 mg
Ashwagandha root
Rhodiola extract
Eleuthero root
Green tea extract 1000 mg (20% EGCG)
Botanical extract 20:1 (equiv. to 300 mg dry root) 250 mg
Vitamin D3 25 ug (1,000 IU)
"""


def test_label_parser_counts_powder_mass_without_equivalence_or_iu_double_count():
    result = parse_and_audit_label_text(LABEL)
    counts = result["calculations"]
    # 585 (salt, compound only) + 900 (blend) + 1000 (extract) + 0.025 (vitamin D3); the 250 mg
    # equivalence line and the IU value are not powder mass, the elemental 82.5 mg is not counted twice
    assert counts["counted_powder_mg"] == 2485.025
    assert counts["capsules_per_serving"] == 2
    assert counts["capsule_fill"]["mg_per_capsule"] == 1242.5
    assert counts["capsule_fill"]["window_max_mg"] == 760.0
    assert counts["capsule_fill"]["status"] == "WARN"


def test_label_parser_reads_salt_pair_and_keeps_the_malate_exception():
    bisglycinate = parse_and_audit_label_text(
        "Serving size: 2 capsules\nMagnesium bisglycinate 585 mg (providing 82.5 mg elemental magnesium)"
    )
    entry = bisglycinate["calculations"]["stoichiometry"][0]
    assert entry["salt"] == "magnesium_bisglycinate"
    assert entry["status"] == "PASS"
    assert entry["theoretical_max_mg"] == 82.48
    assert bisglycinate["advisory_notes"]

    malate = parse_and_audit_label_text("Serving size: 2 capsules\nDi-Magnesium Malate 800 mg (providing 176 mg magnesium)")
    malate_entry = malate["calculations"]["stoichiometry"][0]
    assert "malate" in malate_entry["salt"]
    assert malate_entry["status"] != "WARN"

    inflated = parse_and_audit_label_text("Serving size: 2 capsules\nMagnesium bisglycinate 100 mg (providing 90 mg elemental magnesium)")
    assert inflated["calculations"]["stoichiometry"][0]["status"] == "WARN"
    assert inflated["status"] in ("WARN", "CRITICAL")
    assert inflated["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"


def test_label_parser_reports_standardised_extracts_and_blend_bounds():
    result = parse_and_audit_label_text(LABEL)
    extract = result["calculations"]["standardised_extracts"][0]
    assert extract["percent"] == 20.0
    assert extract["marker_mg"] == 200.0
    blend = result["calculations"]["proprietary_blend"][0]
    assert blend["ingredient_count"] == 3
    assert blend["bounds_max_mg"][0] == 900.0
    assert blend["bounds_max_mg"][-1] == 300.0


def test_label_parser_handles_a_clean_capsule_as_pass_and_an_empty_text_as_invalid():
    clean = parse_and_audit_label_text("Serving size: 2 capsules\nMagnesium bisglycinate 600 mg (providing 84.6 mg elemental magnesium)")
    assert clean["status"] in ("PASS", "INFO")
    assert clean["calculations"]["capsule_fill"]["mg_per_capsule"] == 300.0

    empty = parse_and_audit_label_text("   ")
    assert empty["status"] == "INVALID"
    assert empty["calculations"]["validation_errors"][0]["code"] == "EMPTY_LABEL"


def test_label_parser_handles_a_powder_serving_without_capsule_window():
    powder = parse_and_audit_label_text("Serving size: 1 scoop\nSpirulina 2000 mg\nChlorella 1500 mg")
    assert powder["calculations"]["counted_powder_mg"] == 3500.0
    capsule = powder["calculations"].get("capsule_fill") or {}
    assert capsule.get("status") == "NOT_APPLICABLE"
    assert capsule.get("reason") == "dosage_form=powder_scoop"


# ---------------------------------------------------------------------------
# v1.2.0 epistemic verdicts: truncation guard, advisory notes, ambiguity, ledger
# ---------------------------------------------------------------------------

REMEDIATION = (
    "Pass serving_size_capsules (integer) or include the verbatim 'Serving size: N capsule(s)' line in label_text."
)


def test_truncated_label_without_serving_size_is_insufficient_data_not_pass_or_warn():
    truncated = parse_and_audit_label_text(
        "Ingredient 1: Magnesium bisglycinate 220 mg (providing 31.0 mg elemental magnesium)\n"
        "Ingredient 2: Botanical extract 230 mg\n"
        "Ingredient 4: Vitamin D3 50 ug (2,000 IU)"
    )
    assert truncated["status"] == "INSUFFICIENT_DATA"
    assert truncated["verdict_class"] == "INSUFFICIENT_DATA"
    assert truncated["missing_fields"] == ["serving_size_or_unit_count"]
    assert truncated["remediation"] == REMEDIATION
    assert truncated["human_review_required"] is True
    assert truncated["calculations"]["capsule_fill"]["status"] == "NOT_APPLICABLE"


def test_label_without_any_usable_ingredient_line_is_insufficient_data():
    empty_lines = parse_and_audit_label_text("Supplement facts\nSee packaging for details")
    assert empty_lines["status"] == "INSUFFICIENT_DATA"
    assert empty_lines["verdict_class"] == "INSUFFICIENT_DATA"
    assert empty_lines["missing_fields"] == ["parseable_ingredient_lines"]
    assert empty_lines["remediation"] == REMEDIATION


def test_rounding_advisory_does_not_degrade_a_compliant_label_below_pass():
    label = (
        "Serving size: 2 capsules\n"
        "Magnesium bisglycinate 1000 mg (providing 142.5 mg elemental magnesium)"
    )
    result = parse_and_audit_label_text(label)
    assert result["status"] == "PASS"
    assert result["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"
    assert result["advisory_notes"]
    assert result["calculations"]["capsule_fill"]["mg_per_capsule"] == 500.0
    assert result["calculations"]["capsule_fill"]["status"] == "PASS"


def test_ambiguous_salt_alias_in_a_label_returns_insufficient_data():
    label = (
        "Serving size: 2 capsules\n"
        "Magnesium malate 1000 mg (providing 176 mg elemental magnesium)"
    )
    result = parse_and_audit_label_text(label)
    assert result["status"] == "INSUFFICIENT_DATA"
    assert result["verdict_class"] == "INSUFFICIENT_DATA"
    assert result["human_review_required"] is True
    assert result["reason"] == "AMBIGUOUS_SALT_HYDRATION_OR_GRADE"


def test_counted_and_excluded_lines_make_the_arithmetic_auditable():
    result = parse_and_audit_label_text(LABEL)
    counts = result["calculations"]
    assert [entry["retained_mg"] for entry in counts["counted_lines"]] == [585.0, 900.0, 1000.0, 0.025]
    assert result["authoritative_total_mg_per_capsule"] == round(2485.025 / 2, 3)
    reasons = {entry["reason"] for entry in counts["excluded_lines"]}
    assert reasons == {"dry_herb_equivalence", "iu_or_trace_unit", "elemental_sub_declaration"}
    dry = next(entry for entry in counts["excluded_lines"] if entry["reason"] == "dry_herb_equivalence")
    assert dry["excluded_mg"] == 550.0
    elemental = next(entry for entry in counts["excluded_lines"] if entry["reason"] == "elemental_sub_declaration")
    assert elemental["excluded_mg"] == 82.5


def test_every_tool_answer_carries_the_four_level_verdict_class():
    values = {"PROVEN_ARITHMETIC_ANOMALY", "PROBABLE_ANOMALY", "INSUFFICIENT_DATA", "COMPLIANT_NO_ANOMALY_DETECTED"}
    assert set(check_stoichiometry("magnesium bisglycinate", 1000, 160.0)) >= {"verdict_class", "advisory_notes"}
    assert check_stoichiometry("magnesium bisglycinate", 1000, 160.0)["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    assert check_proprietary_blend(1000, 5)["verdict_class"] in values
    assert check_capsule_capacity(700, 1)["verdict_class"] == "PROBABLE_ANOMALY"
    assert check_capsule_capacity(960, 1)["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    assert check_heavy_metals_loq("lead", 2, 0.05, below_loq=True)["verdict_class"] in values
    assert check_eu_regulatory_status("beta-NMN", 300)["verdict_class"] in values
    assert audit_micronutrient_stack([{"name": "Zinc", "dose": 30, "unit": "mg"}])["verdict_class"] in values
    assert verify_opencoa_document(_document())["verdict_class"] == "COMPLIANT_NO_ANOMALY_DETECTED"


# ---------------------------------------------------------------------------
# Vitamin A (preformed retinol) versus beta-carotene (provitamin A)
# ---------------------------------------------------------------------------


def test_vitamin_a_retinol_keeps_its_iu_factor_and_retinol_ul():
    result = audit_micronutrient_stack([{"name": "Retinyl palmitate", "dose": 11000, "unit": "IU"}])
    calc = result["calculations"]
    assert calc["totals"]["vitamin_a"] == pytest.approx(3300.0)
    assert calc["comparisons"]["vitamin_a"]["verdict"] == "EXCEEDS_EFSA_TOXICOLOGICAL_UL"
    assert calc["assumptions"] == []


def test_generic_vitamin_a_in_iu_is_read_as_retinol_with_an_explicit_assumption():
    result = audit_micronutrient_stack([{"name": "Vitamin A", "dose": 11000, "unit": "IU"}])
    calc = result["calculations"]
    assert calc["totals"]["vitamin_a"] == pytest.approx(3300.0)
    assert calc["assumptions"] == [GENERIC_VITAMIN_A_IU_NOTE]
    assert "0.3 µg RE" in calc["assumptions"][0]
    assert "3,000 µg RE" in calc["assumptions"][0]


def test_beta_carotene_never_enters_the_retinol_ul_nor_the_swiss_retinol_bar():
    stack = [{"name": "Beta-carotene", "dose": 10, "unit": "mg"}]
    efsa = audit_micronutrient_stack(stack)["calculations"]
    assert "vitamin_a" not in efsa["totals"]
    assert efsa["totals"]["beta_carotene"] == pytest.approx(10.0)
    assert efsa["comparisons"]["beta_carotene"]["verdict"] == "NO_EFSA_UL"

    swiss = audit_micronutrient_stack(stack, jurisdiction="CH")["calculations"]
    assert "vitamin_a" not in swiss["totals"]
    assert swiss["comparisons"]["beta_carotene"]["national_verdict"] == "EXCEEDS_BINDING_STATUTORY_CAP"

    retinol = audit_micronutrient_stack([{"name": "Retinol", "dose": 0.5, "unit": "mg"}], jurisdiction="CH")["calculations"]
    assert retinol["comparisons"]["vitamin_a"]["national_verdict"] == "EXCEEDS_BINDING_STATUTORY_CAP"


def test_beta_carotene_france_7_mg_is_a_non_binding_advisory_with_the_smokers_note():
    calc = audit_micronutrient_stack([{"name": "Beta-carotene", "dose": 9, "unit": "mg"}], jurisdiction="FR")["calculations"]
    assert calc["comparisons"]["beta_carotene"]["national_reference"] == 7.0
    assert calc["comparisons"]["beta_carotene"]["national_binding"] is False
    assert calc["comparisons"]["beta_carotene"]["national_verdict"] == "EXCEEDS_NON_BINDING_ADVISORY"
    assert any("smokers" in text for text in calc["interactions"])
    advisory = next(text for text in calc["interactions"] if "Beta-carotene" in text)
    assert "non-binding advisory (smoker precaution)" in advisory
    assert "never a statutory ceiling" in advisory
    assert "1 ug RE = 6 ug" in advisory
    assert "8.16 mg" in advisory


def test_beta_carotene_in_iu_is_refused_with_unconvertible_unit_and_not_totalled():
    result = audit_micronutrient_stack([{"name": "Beta-carotene", "dose": 10000, "unit": "IU"}])
    calc = result["calculations"]
    codes = [error["code"] for error in calc["validation_errors"]]
    assert codes == ["UNCONVERTIBLE_UNIT"]
    assert "RE and RAE" in calc["validation_errors"][0]["message"]
    assert "beta_carotene" not in calc["totals"]
    assert calc["unconverted"] == ["Beta-carotene"]
    assert result["status"] == "INVALID"


def test_beta_carotene_accepts_mg_and_micrograms():
    calc = audit_micronutrient_stack([{"name": "Beta-carotene", "dose": 500, "unit": "ug"}])["calculations"]
    assert calc["totals"]["beta_carotene"] == pytest.approx(0.5)
    assert calc["validation_errors"] == []


# ---------------------------------------------------------------------------
# v1.2.0 corrective interface: compact verdict-first payload, neutral light fill,
# explicit serving_size_capsules
# ---------------------------------------------------------------------------

STANDARD_LABEL = """Serving size: 4 capsule(s) (two-piece hard capsule, size 00).
Ingredient 1: Magnesium bisglycinate 1010 mg (providing 142.4 mg elemental magnesium).
Ingredient 2: Botanical extract standardised to 5% marker, 750 mg.
Ingredient 3: Botanical extract 10:1 (equiv. to 600 mg dry root) 250 mg.
Ingredient 4: Vitamin D3 50 ug (2,000 IU)."""


def test_parse_output_is_compact_and_verdict_first():
    result = parse_and_audit_label_text(LABEL)
    assert list(result)[:4] == [
        "status",
        "verdict_class",
        "authoritative_total_mg_per_capsule",
        "advisory_notes",
    ]
    assert len(json.dumps(result, ensure_ascii=False)) < 2000
    standard = parse_and_audit_label_text(STANDARD_LABEL)
    assert len(json.dumps(standard, ensure_ascii=False)) < 1800
    assert json.dumps(standard, ensure_ascii=False).startswith('{"status": ')
    assert "verdict_class" in json.dumps(standard, ensure_ascii=False)[:200]


def test_serving_size_capsules_parameter_clears_the_truncation_guard():
    body = (
        "Ingredient 1: Magnesium bisglycinate 220 mg (providing 31.0 mg elemental magnesium)\n"
        "Ingredient 2: Botanical extract 230 mg"
    )
    missing = parse_and_audit_label_text(body)
    assert missing["status"] == "INSUFFICIENT_DATA"
    assert missing["remediation"] == REMEDIATION

    supplied = parse_and_audit_label_text(body, serving_size_capsules=2)
    assert supplied["status"] in ("PASS", "INFO")
    assert supplied["calculations"]["capsules_per_serving"] == 2
    assert supplied["authoritative_total_mg_per_capsule"] == round(450.0 / 2, 3)
    assert supplied["calculations"]["capsule_fill"]["status"] in ("PASS", "INFO")

    # a non-positive count never clears the guard
    assert parse_and_audit_label_text(body, serving_size_capsules=0)["status"] == "INSUFFICIENT_DATA"
    assert parse_and_audit_label_text(body, serving_size_capsules=-3)["status"] == "INSUFFICIENT_DATA"

    # the printed serving line keeps priority over the parameter
    printed = parse_and_audit_label_text("Serving size: 3 capsules\n" + body, serving_size_capsules=9)
    assert printed["calculations"]["capsules_per_serving"] == 3


def test_light_fill_is_worded_neutrally_and_never_reads_as_an_overload():
    result = parse_and_audit_label_text(STANDARD_LABEL)
    fill = result["calculations"]["capsule_fill"]
    assert fill["status"] == "PASS"
    assert result["status"] == "PASS"
    assert "below the fill window floor" not in json.dumps(result, ensure_ascii=False)
    assert fill["reading"].endswith("Within physical capacity (light fill; not an AP-M02 overload breach).")

    direct = check_capsule_capacity(400.0, 4, "hard_capsule", "00")
    assert direct["status"] == "PASS"
    assert "Within physical capacity (light fill; not an AP-M02 overload breach)." in direct["calculations"]["reading"]
