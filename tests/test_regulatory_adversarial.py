"""Regulatory adversarial battery T01 to T10: (EU) 2023/915, EFSA UL and the four authority tiers."""
from __future__ import annotations

import json
from pathlib import Path

from acta_probata_mcp import tools as T

HEAD = ("Certificate of analysis — finished product, lot FIN-900, tested 2026-12-01, ISO/IEC 17025 ILAC-MRA\n"
        "Microbiology Ph. Eur. 5.1.4: total aerobic count 1.0E+03 CFU/g, yeast and mould 10 CFU/g, Salmonella absent in 25 g\n")


def coa_text(assay: str, metals: str) -> str:
    return HEAD + assay + metals


def gate(label: str, coa: str, serving: float) -> dict:
    return T.evaluate_evidence_readiness(label_text=label, coa_text=coa, daily_serving_g=serving, reference_date="2026-12-28")


def tiers(result: dict) -> list:
    return result["summary"]["authority_tiers_triggered"]


def test_t01_lead_within_eu_limit_but_above_prop65_is_a_state_threshold_not_eu_law():
    result = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 2.0 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "ca_prop65_warning_threshold_exceeded" in result["advisory_notes"]
    assert tiers(result) == ["state_or_private_threshold"]


def test_t01b_lead_2_5_mg_kg_at_3_g_per_day_is_usp_not_eu_law():
    result = gate("Serving size: 2 capsules\nVitamin C 500 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 2.5 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  3.0)
    assert result["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "pharmacopoeial_technical" in tiers(result)
    assert "binding_eu_law" not in tiers(result)


def test_t02_lead_above_the_eu_limit_is_binding_eu_law():
    result = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 4.0 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "binding_eu_law" in tiers(result)


def test_t03_cadmium_2_on_a_standard_supplement_exceeds_the_eu_limit():
    result = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 2.0 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  0.5)
    assert result["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "binding_eu_law" in tiers(result)
    assert "eu_2023_915_seaweed_cadmium_3mg_kg_applied" not in result["advisory_notes"]


def test_t04_cadmium_2_on_a_dried_seaweed_supplement_is_within_the_3mg_kg_seaweed_limit():
    result = gate("Serving size: 2 capsules\nSpirulina powder 1000 mg\nOther ingredients: silica",
                  coa_text("Assay: HPLC Phycocyanin 99.1%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 2.0 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "eu_2023_915_seaweed_cadmium_3mg_kg_applied" in result["advisory_notes"]
    assert result["anomaly_detected"] is False


def test_t05_mercury_above_the_eu_limit_is_binding_eu_law():
    result = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.12 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "binding_eu_law" in tiers(result)


def test_t06a_total_arsenic_at_low_exposure_is_conforming_without_any_eu_maximum_level():
    result = gate("Serving size: 2 capsules\nSpirulina powder 1000 mg\nOther ingredients: silica",
                  coa_text("Assay: HPLC Phycocyanin 99.1%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\nArsenic (As) 0.20 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "no_general_eu_ml_for_arsenic_in_supplements" in result["advisory_notes"]
    assert "binding_eu_law" not in tiers(result)


def test_t06b_total_arsenic_above_15_ug_per_day_without_speciation_requires_speciation():
    result = gate("Serving size: 2 capsules\nSpirulina powder 1000 mg\nOther ingredients: silica",
                  coa_text("Assay: HPLC Phycocyanin 99.1%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\nArsenic (As) 12.0 mg/kg\n"),
                  2.0)
    assert result["evidence_level"] == "E1_INSUFFICIENT_EVIDENCE"
    assert "inorganic_arsenic_speciation_hplc_icp_ms" in result["missing_artifacts"]
    assert "binding_eu_law" not in tiers(result)
    assert "pharmacopoeial_technical" in tiers(result)


def test_t06c_measured_inorganic_arsenic_above_15_ug_per_day_is_usp_not_eu_law():
    result = gate("Serving size: 2 capsules\nSpirulina powder 1000 mg\nOther ingredients: silica",
                  coa_text("Assay: HPLC Phycocyanin 99.1%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\nInorganic arsenic (iAs) 10.0 mg/kg\n"),
                  2.0)
    assert result["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "pharmacopoeial_technical" in tiers(result)
    assert "binding_eu_law" not in tiers(result)


def test_t07_vitamin_b6_above_efsa_ul_12_mg_is_scientific_tier_only():
    result = gate("Serving size: 1 capsule\nVitamin B6 20 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin B6 99.0%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "efsa_ul_exceedance_advisory" in result["advisory_notes"]
    assert tiers(result) == ["scientific_efsa_ul"]
    ul = T._core.efsa_ul()
    assert ul["vitamin_b6"]["ul"] == 12.0 and ul["selenium"]["ul"] == 255.0
    assert ul["magnesium"]["ul"] == 250.0 and ul["vitamin_d"]["ul"] == 100.0
    assert ul["zinc"]["ul"] == 25.0 and ul["folate"]["ul"] == 1000.0


def test_t08_selenium_above_efsa_ul_255_ug_is_scientific_tier_only():
    result = gate("Serving size: 1 capsule\nSelenium 275 ug\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Selenium 99.2%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "efsa_ul_exceedance_advisory" in result["advisory_notes"]
    assert tiers(result) == ["scientific_efsa_ul"]
    assert "binding_eu_law" not in tiers(result)


def test_t09_epistemic_limit_states_single_product_adult_scope():
    result = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                  coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                  1.0)
    limits = result["epistemic_limits"]
    assert "Single-product assessment for a healthy adult only" in limits
    assert "cumulative intake" in limits and "paediatric" in limits


def test_t10_a_result_without_unit_or_an_assay_without_method_is_never_e3():
    no_method = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                     coa_text("Assay: Vitamin C 99.2%\n", "Lead (Pb) 0.02 mg/kg\nCadmium (Cd) 0.01 mg/kg\nMercury (Hg) 0.002 mg/kg\n"),
                     1.0)
    assert no_method["evidence_level"] != "E3_DOCUMENTARY_VERIFIED"
    assert "analytical_method" in no_method["missing_artifacts"]
    no_unit = gate("Serving size: 1 capsule\nVitamin C 100 mg\nOther ingredients: rice flour",
                   coa_text("Assay: HPLC Vitamin C 99.2%\n", "Lead (Pb) 0.02\nCadmium (Cd) 0.01\nMercury (Hg) 0.002\n"),
                   1.0)
    assert no_unit["evidence_level"] != "E3_DOCUMENTARY_VERIFIED"
    no_method_opencoa = T.evaluate_evidence_readiness(
        label_text="Serving size: 1 capsule\nCoenzyme Q10 100 mg",
        opencoa_json=json.dumps({
            "schema_version": "1.0.0", "document_id": "EX-2027-001", "scope": "finished_product",
            "product": {"name": "Example", "batch_number": "EX-1"},
            "laboratory": {"name": "Example Lab", "analysis_date": "2026-12-01", "iso_17025_certificate_number": "ISO-1"},
            "assays": [{"analyte": "Coenzyme Q10", "cas_number": "303-98-0", "label_claim": 100, "measured_value": 99.0,
                        "loq": 0.5, "unit": "mg/serving", "by_input_only": False, "status": "PASS"}],
        }), daily_serving_g=0.5, reference_date="2026-12-28")
    assert no_method_opencoa["evidence_level"] != "E3_DOCUMENTARY_VERIFIED"
    assert "analytical_method" in no_method_opencoa["missing_artifacts"]
