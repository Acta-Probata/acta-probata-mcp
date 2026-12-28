"""Open Evidence Readiness Protocol (E0-E3): 32 canonical vectors, budget, ReDoS and tool surface."""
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
    "E3_DOCUMENTARY_VERIFIED": "documentary_checks_passed_state_scope_limit",
}


def run(vector):
    return T.evaluate_evidence_readiness(
        label_text=vector["label_text"],
        coa_text=vector["coa_text"],
        opencoa_json=vector["opencoa_json"],
        daily_serving_g=vector["daily_serving_g"],
        reference_date=vector["reference_date"],
    )


def test_the_fixture_holds_thirty_two_balanced_vectors():
    assert len(VECTORS) == 32
    for level in LEVELS:
        assert sum(1 for vector in VECTORS if vector["expected"] == level) == 8, level


@pytest.mark.parametrize("vector", VECTORS, ids=[vector["id"] for vector in VECTORS])
def test_vector_reaches_its_expected_state(vector):
    result = run(vector)
    level = vector["expected"]
    assert result["evidence_level"] == level, (vector["id"], result["evidence_level"], result["triggered_specs"])
    assert result["ai_guidance"] == GUIDANCE[level]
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
