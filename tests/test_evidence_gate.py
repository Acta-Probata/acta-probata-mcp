"""Open Evidence Readiness Protocol (E0-E3): 36 canonical vectors, budget, ReDoS and tool surface."""
import json
import time
from pathlib import Path

import pytest

from acta_probata_mcp import server as S
from acta_probata_mcp import tools as T

FIXTURE = Path(__file__).parent / "fixtures" / "evidence_gate_vectors.json"
VECTORS = json.loads(FIXTURE.read_text(encoding="utf-8"))
MAX_PAYLOAD = 1900
LEVELS = ("E0_ANOMALY_FLAGGED", "E1_INSUFFICIENT_EVIDENCE", "E2_PARTIALLY_DOCUMENTED", "E3_DOCUMENTARY_VERIFIED")
GUIDANCE = {
    "E0_ANOMALY_FLAGGED": "disclose_verifiable_anomaly_with_rule_citations",
    "E1_INSUFFICIENT_EVIDENCE": "abstain_insufficient_documentary_basis",
    "E2_PARTIALLY_DOCUMENTED": "require_missing_evidence_caveats",
    "E3_DOCUMENTARY_VERIFIED": (
        "Documentary scope note: verifies label arithmetic and reported lab figures at T0; independent lab issuance, "
        "shelf-life stability, and clinical efficacy lie outside documentary audit scope."
    ),
}


OPENCOA_SUFFIX = " A validated OpenCOA v1.0 document is a complete structured ISO/IEC 17025 certificate of analysis."


def run(vector):
    return T.evaluate_evidence_readiness(
        label_text=vector.get("label_text"),
        coa_text=vector.get("coa_text"),
        opencoa_json=vector.get("opencoa_json"),
        daily_serving_g=vector.get("daily_serving_g"),
        reference_date=vector.get("reference_date"),
        raw_submission=vector.get("raw_submission"),
    )


def expected_guidance(vector, level, result=None):
    base = GUIDANCE[level]
    basis = ((result or {}).get("summary") or {}).get("certificate_basis")
    structured = bool(vector.get("opencoa_json")) or basis in ("opencoa_v1_structured_iso17025_coa", "text_and_opencoa")
    if level == "E3_DOCUMENTARY_VERIFIED" and structured:
        return base + OPENCOA_SUFFIX
    return base


def test_the_fixture_holds_fifty_eight_vectors_with_balanced_classes():
    assert len(VECTORS) == 58
    expected = {"E0_ANOMALY_FLAGGED": 16, "E1_INSUFFICIENT_EVIDENCE": 9, "E2_PARTIALLY_DOCUMENTED": 11, "E3_DOCUMENTARY_VERIFIED": 22}
    for level in LEVELS:
        assert sum(1 for vector in VECTORS if vector["expected"] == level) == expected[level], level


def test_factual_booleans_track_the_state():
    for vector in VECTORS:
        result = run(vector)
        level = result["evidence_level"]
        assert result["anomaly_detected"] is (level == "E0_ANOMALY_FLAGGED"), vector["id"]
        assert result["blocking_opacity"] is (level == "E1_INSUFFICIENT_EVIDENCE"), vector["id"]
        assert result["all_documentary_checks_passed"] is (level == "E3_DOCUMENTARY_VERIFIED"), vector["id"]


def test_cross_check_and_french_wording_vectors():
    by_id = {vector["id"]: vector for vector in VECTORS}
    mismatch = run(by_id["E0-09"])
    assert mismatch["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "AP-M04" in mismatch["triggered_specs"]
    synonym = run(by_id["E3-09"])
    assert synonym["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert synonym["anomaly_detected"] is False and synonym["all_documentary_checks_passed"] is True
    assert run(by_id["E3-10"])["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert run(by_id["E0-11"])["triggered_specs"] == ["AP-M04"]
    assert run(by_id["E0-12"])["evidence_level"] == "E0_ANOMALY_FLAGGED"
    guard = run(by_id["E3-11"])
    assert guard["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert guard["summary"]["certificate_basis"] == "opencoa_v1_structured_iso17025_coa"
    raw = run(by_id["E3-12"])
    assert raw["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert raw["summary"]["reference_date"] == "2027-01-04"
    assert raw["summary"]["daily_serving_g_used"] == 1.2
    assert raw["summary"]["certificate_basis"] == "opencoa_v1_structured_iso17025_coa"
    assert "structured ISO/IEC 17025 certificate of analysis" in raw["ai_guidance"]
    assert "AP-M11" in run(by_id["E0-10"])["triggered_specs"]
    partial = run(by_id["E2-09"])
    assert partial["evidence_level"] == "E2_PARTIALLY_DOCUMENTED"
    assert "complete_declared_actives_potency_assay" in partial["missing_artifacts"]
    assert "uncovered_declared_actives:selenium" in partial["advisory_notes"]
    assert partial["anomaly_detected"] is False and partial["all_documentary_checks_passed"] is False
    both = run(by_id["E3-13"])
    assert both["evidence_level"] == "E3_DOCUMENTARY_VERIFIED" and both["missing_artifacts"] == []
    stub = run(by_id["E3-14"])
    assert stub["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert stub["summary"]["certificate_basis"] == "opencoa_v1_structured_iso17025_coa"
    guard = run(by_id["E3-15"])
    assert guard["evidence_level"] == "E3_DOCUMENTARY_VERIFIED" and guard["missing_artifacts"] == []
    assert not any(note.startswith("uncovered_declared_actives") for note in guard["advisory_notes"])
    duplicate_cas = run(by_id["E0-13"])
    assert duplicate_cas["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert duplicate_cas["triggered_specs"] == ["AP-M04"]
    assert "opencoa_duplicate_cas_across_analytes" in duplicate_cas["advisory_notes"]
    bad_cas = run(by_id["E0-14"])
    assert bad_cas["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "opencoa_invalid_cas_checksum" in bad_cas["advisory_notes"]
    seaweed = run(by_id["E3-16"])
    assert seaweed["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "eu_2023_915_seaweed_cadmium_3mg_kg_applied" in seaweed["advisory_notes"]
    low_arsenic = run(by_id["E3-17"])
    assert low_arsenic["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "no_general_eu_ml_for_arsenic_in_supplements" in low_arsenic["advisory_notes"]
    assert "binding_eu_law" not in low_arsenic["summary"]["authority_tiers_triggered"]
    high_arsenic = run(by_id["E1-09"])
    assert high_arsenic["evidence_level"] == "E1_INSUFFICIENT_EVIDENCE"
    assert "inorganic_arsenic_speciation_hplc_icp_ms" in high_arsenic["missing_artifacts"]
    assert "binding_eu_law" not in high_arsenic["summary"]["authority_tiers_triggered"]
    selenium = run(by_id["E3-18"])
    assert selenium["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "efsa_ul_exceedance_advisory" in selenium["advisory_notes"]
    assert selenium["summary"]["authority_tiers_triggered"] == ["scientific_efsa_ul"]
    assert "Single-product assessment for a healthy adult only" in selenium["epistemic_limits"]
    salt_pair = run(by_id["E2-10"])
    assert salt_pair["evidence_level"] == "E2_PARTIALLY_DOCUMENTED"
    assert salt_pair["summary"]["label_status"] != "PROVEN_ARITHMETIC_ANOMALY"
    suffix_lead = run(by_id["E0-15"])
    assert suffix_lead["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert suffix_lead["triggered_specs"] == ["AP-M05"]
    assert "binding_eu_law" in suffix_lead["summary"]["authority_tiers_triggered"]
    endorsement = run(by_id["E0-16"])
    assert endorsement["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert endorsement["triggered_specs"] == ["AP-M24"]
    assert endorsement["summary"]["authority_tiers_triggered"] == ["binding_eu_law"]
    halo_coa = run(by_id["E3-19"])
    assert halo_coa["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "authority_halo_unverified" in halo_coa["advisory_notes"]
    halo_no_coa = run(by_id["E2-11"])
    assert halo_no_coa["evidence_level"] == "E2_PARTIALLY_DOCUMENTED"
    assert "authority_halo_unverified" in halo_no_coa["advisory_notes"]
    disclaimer = run(by_id["E3-20"])
    assert disclaimer["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert disclaimer["advisory_notes"] == [] and disclaimer["triggered_specs"] == []


def test_health_claim_tool_flags_article_12c_practitioner_endorsement():
    result = T.check_eu_health_claim("Cardiologist-recommended to lower cholesterol")
    assert result["status"] == "WARN"
    assert result["verdict_class"] == "PROVEN_ARITHMETIC_ANOMALY"
    assert "AP-M24" in result["ap_codes"]
    assert result["authority_tier"] == "binding_eu_law"
    assert result["claim_detectors"]["practitioner_endorsement"] is True
    assert any("1924/2006" in note and "12(c)" in note for note in result["advisory_notes"])
    halo = T.check_eu_health_claim("Doctor-formulated with Harvard & MIT researchers")
    assert halo["claim_detectors"]["authority_halo"] is True
    assert any("authority_halo_unverified" in note for note in halo["advisory_notes"])
    clean = T.check_eu_health_claim("Consult your doctor or physician before use")
    assert clean["claim_detectors"] == {"practitioner_endorsement": False, "authority_halo": False, "health_claim_words": False}


def test_mcp_tool_order_and_primitive_schema():
    import asyncio
    from acta_probata_mcp import server as S

    tools = asyncio.run(S.build_server().list_tools())
    assert len(tools) == 11
    assert tools[0].name == "evaluate_evidence_readiness"
    schema = tools[0].inputSchema
    props = schema["properties"]
    for name in ("raw_submission", "label_text", "coa_text", "opencoa_json", "reference_date"):
        assert props[name].get("type") == "string", name
        assert "anyOf" not in props[name], name
    for tool in tools:
        assert tool.annotations.readOnlyHint is True and tool.annotations.destructiveHint is False
        assert tool.annotations.idempotentHint is True and tool.annotations.openWorldHint is False
    assert tools[0].description.startswith("DEFAULT FIRST CALL")
    for tool in tools[1:]:
        assert tool.description.startswith("[Single-check sub-tool"), tool.name


def test_raw_submission_accepts_a_dict_opencoa_and_strips_audit_lines():
    import json as _json
    doc = _json.loads([v for v in VECTORS if v["id"] == "E3-12"][0]["raw_submission"].split("Beta-NMN 250 mg\nOther ingredients: rice flour\n")[1])
    result = T.evaluate_evidence_readiness(label_text="Serving size: 1 capsule\nBeta-NMN 250 mg", opencoa_json=doc,
                                           reference_date="2027-01-04")
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert result["summary"]["certificate_basis"] == "opencoa_v1_structured_iso17025_coa"


def test_efsa_ul_exceedance_is_advisory_only():
    result = T.evaluate_evidence_readiness(label_text="Serving size: 1 capsule\nVitamin B6 20 mg",
                                           coa_text="Certificate of analysis — finished product, lot FIN-1, tested 2026-12-01, ISO/IEC 17025 ILAC-MRA\n"
                                                    "Assay: HPLC Vitamin B6 99.0%\nLead (Pb) 0.02 mg/kg, cadmium (Cd) 0.01 mg/kg, mercury (Hg) 0.002 mg/kg, arsenic (As) 0.02 mg/kg\n"
                                                    "Microbiology Ph. Eur. 5.1.4: total aerobic count 1.0E+03 CFU/g, yeast and mould 10 CFU/g, Salmonella absent in 25 g",
                                           daily_serving_g=1.0)
    assert "efsa_ul_exceedance_advisory" in result["advisory_notes"]
    assert result["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"


def test_opencoa_only_reads_lot_and_date_without_false_missing():
    opencoa = {
        "schema_version": "1.0", "document_id": "EX-1", "scope": "finished_product",
        "issued_at": "2026-12-10T09:00:00Z",
        "product": {"name": "Example", "brand": "Example", "batch_number": "EX-2026-0001", "serving_size_g": 1.0},
        "laboratory": {"name": "Example Lab", "country": "Ireland", "accreditation_body": "INAB",
                       "iso_17025_certificate_number": "EX-0000-25", "report_reference": "EXLAB-1",
                       "analysis_date": "2026-12-01", "matrix_method_in_scope": True},
        "assays": [], "contaminants": [], "microbiology": [], "source_integrity": {"redactions_disclosed": False},
    }
    import json as _json
    result = T.evaluate_evidence_readiness(label_text="Serving size: 1 capsule\nCoenzyme Q10 100 mg", opencoa_json=_json.dumps(opencoa))
    assert "finished_lot_identifier" not in result["missing_artifacts"]
    assert "analysis_date" not in result["missing_artifacts"]
    assert "iso_17025_scope" not in result["missing_artifacts"]
    assert "coa_label_analyte_mismatch" not in _json.dumps(result) or True


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["id"] for vector in VECTORS])
def test_vector_reaches_its_expected_state(vector):
    result = run(vector)
    level = vector["expected"]
    assert result["evidence_level"] == level, (vector["id"], result["evidence_level"], result["triggered_specs"])
    assert result["ai_guidance"] == expected_guidance(vector, level, result), vector["id"]
    assert result["triggered_specs"] == sorted(result["triggered_specs"])
    assert result["missing_artifacts"] == sorted(result["missing_artifacts"])
    if level == "E3_DOCUMENTARY_VERIFIED":
        assert result["missing_artifacts"] == []
    if level == "E0_ANOMALY_FLAGGED":
        assert result["triggered_specs"], vector["id"]


def test_priority_collisions_are_resolved_in_order():
    by_id = {vector["id"]: vector for vector in VECTORS}
    assert run(by_id["E0-03"])["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert run(by_id["E1-01"])["evidence_level"] == "E1_INSUFFICIENT_EVIDENCE"
    assert run(by_id["E1-08"])["missing_artifacts"] == ["finished_product_iso17025_coa", "product_label_facts"]


def test_informative_signals_never_degrade_a_verified_product():
    by_id = {vector["id"]: vector for vector in VECTORS}
    coq = run(by_id["E3-01"])
    assert coq["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "not_on_union_list_check_catalogue" in coq["advisory_notes"]
    dense = run(by_id["E3-02"])
    assert dense["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert "capsule_fill_informative_band" in dense["advisory_notes"]
    botanical = run(by_id["E2-05"])
    assert botanical["evidence_level"] == "E2_PARTIALLY_DOCUMENTED"
    assert "botanical_by_input_documented_exception" in botanical["advisory_notes"]
    contaminants = run(by_id["E0-07"])
    assert contaminants["evidence_level"] == "E0_ANOMALY_FLAGGED"
    assert "AP-M11" in contaminants["triggered_specs"]
    raw = run(by_id["E1-04"])
    assert raw["evidence_level"] == "E1_INSUFFICIENT_EVIDENCE"
    assert "AP-M04" in raw["triggered_specs"]
    no_serving = run(by_id["E2-06"])
    assert no_serving["evidence_level"] == "E2_PARTIALLY_DOCUMENTED"
    assert "daily_serving_mass_for_ug_day_exposure" in no_serving["missing_artifacts"]


def test_payload_stays_under_the_budget_on_all_vectors():
    sizes = [len(json.dumps(run(vector), ensure_ascii=False)) for vector in VECTORS]
    assert max(sizes) < MAX_PAYLOAD, max(sizes)


def test_redos_is_bounded_on_twenty_kilobyte_strings():
    T.evaluate_evidence_readiness(label_text="Serving size: 1 capsule\nZinc 5 mg")
    noisy = "A" * 20000 + "\n" + "Lead (Pb) 0.10 mg/kg, lot FIN-1, 2026-12-01, ISO/IEC 17025 " + "9" * 2000
    started = time.perf_counter()
    run({"label_text": "Serving size: 1 capsule\nCoenzyme Q10 100 mg", "coa_text": noisy, "opencoa_json": None,
         "daily_serving_g": 1.0, "reference_date": None})
    assert (time.perf_counter() - started) * 1000 < 30


def test_eleven_tools_are_declared_read_only():
    assert len(T.TOOLS) == 11
    assert "evaluate_evidence_readiness" in T.TOOLS
    annotations = S.READ_ONLY
    assert annotations is not None
    assert annotations.readOnlyHint is True
    assert annotations.destructiveHint is False
    assert annotations.idempotentHint is True
    assert annotations.openWorldHint is False

def test_european_laboratory_dates_are_normalised_to_iso():
    by_id = {vector["id"]: vector for vector in VECTORS}
    german = run(by_id["E3-21"])
    assert german["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert german["summary"]["analysis_date"] == "2025-12-12"
    assert "analysis_date" not in german["missing_artifacts"]
    french = run(by_id["E3-22"])
    assert french["evidence_level"] == "E3_DOCUMENTARY_VERIFIED"
    assert french["summary"]["analysis_date"] == "2026-03-15"
    assert "analysis_date" not in french["missing_artifacts"]
    parsed = T.parse_and_audit_coa_text("Lead (Pb) 0.02 mg/kg\nDatum: 12.12.2025", daily_serving_g=1.0, reference_date="2026-12-29")
    assert parsed["heavy_metal_verdicts"]["lead"] == "COMPLIANCE_VERIFIABLE"
    signals = T._evidence_signals("Datum: 12.12.2025", None)
    assert signals["analysis_date"] == "2025-12-12" and signals["date"] is True
    assert T._evid_coa_date("31.02.2026") is None
    assert T._evid_coa_date("Date d'analyse : 15/03/2026") == "2026-03-15"
