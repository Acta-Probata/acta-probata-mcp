"""Wiring checks: the engines read the canonical core and apply the 2026 amendment and the tri-state."""

from __future__ import annotations

from acta_probata_mcp import constants as C
from acta_probata_mcp.tools import check_eu_regulatory_status, check_stoichiometry, parse_and_audit_label_text


def test_engines_read_the_core_tables():
    assert len(C.MINERAL_SALTS) >= 68
    assert C.MINERAL_SALTS["magnesium_bisglycinate"]["percent"] == 14.1
    assert len(C.EFSA_UL) >= 31
    assert C.EFSA_UL["vitamin_e"]["ul"] == 300.0 and C.EFSA_UL["calcium"]["ul"] == 2500.0
    assert C.EFSA_UL["copper"]["ul"] == 5.0 and C.EFSA_UL["iodine"]["ul"] == 600.0
    assert C.EFSA_UL["iron"]["ul"] is None and C.EFSA_UL["iron"]["status"] == "ul_not_derived"
    assert C.NOVEL_FOODS["beta_nmn"]["authorising"] == "(EU) 2026/2732"
    assert C.NOVEL_FOODS["nr_cl"]["pregnancy_max_per_day"] == 230.0


def test_french_and_german_aliases_resolve_through_the_core():
    for alias in ("bisglycinate de magnésium", "Magnesiumbisglycinat", "magnesium glycinate"):
        result = check_stoichiometry(alias, 1000, 141.0)
        assert result["status"] == "PASS", alias
        assert result["calculations"]["theoretical_max_mg"] == 141.0


def test_monacolins_follow_regulation_2026_2677_part_a():
    result = check_eu_regulatory_status("monacolin K", 3)
    assert result["status"] == "CRITICAL"
    assert result["calculations"]["union_status"] == "Annex III Part A"
    reading = result["calculations"]["reading"]
    assert "2026/2677" in reading and "prohibited" in reading
    assert result["calculations"]["transitional_stock_until"] == "2027-12-29"
    assert "2027" in reading


def test_absent_from_the_union_list_is_info_never_a_prohibition():
    for name in ("Coenzyme Q10", "L-tryptophan", "L-theanine", "Alpha-lipoic acid"):
        result = check_eu_regulatory_status(name, 200)
        assert result["status"] == "INFO", name
        assert "not imply prohibition" in result["calculations"]["reading"]


def test_unauthorised_novel_food_stays_critical():
    for name in ("Urolithin A", "Fisetin", "Pterostilbene"):
        assert check_eu_regulatory_status(name, 100)["status"] == "CRITICAL"


def test_nutrient_without_ul_is_info_not_a_false_alert():
    result = check_eu_regulatory_status("Vitamin B12", 1000)
    assert result["status"] == "INFO"
    assert "No EFSA tolerable upper intake level" in result["calculations"]["reading"]


def test_label_payload_stays_under_two_thousand_characters():
    label = (
        "Serving size: 2 capsules\n"
        "Magnesium bisglycinate 585 mg (providing 82.5 mg elemental magnesium)\n"
        "Proprietary Blend 900 mg\n"
        "Ashwagandha root\n"
        "Green tea extract 1000 mg (20% EGCG)\n"
        "Vitamin D3 25 ug (1,000 IU)"
    )
    import json

    payload = json.dumps(parse_and_audit_label_text(label), ensure_ascii=False)
    assert len(payload) < 2000
    assert list(parse_and_audit_label_text(label))[:4] == [
        "status",
        "verdict_class",
        "authoritative_total_mg_per_capsule",
        "advisory_notes",
    ]
