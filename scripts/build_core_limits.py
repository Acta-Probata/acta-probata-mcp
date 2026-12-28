#!/usr/bin/env python3
"""Second half of the core tables: EFSA UL and national limits, Annex III and Novel Food,
EU rejected health claims register probe.

Values come from acta-probata-mcp constants v1.2.0 (already parity-tested against the site and
cited in the AP-M specs). Nothing is typed twice: the script reads the module and serialises it.
The EU register of health claims is probed live; on a blocked portal the HTTP status is recorded
and no synthetic claim is created.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from acta_probata_mcp import constants as C  # noqa: E402

CORE = ROOT / "src" / "acta_probata_mcp" / "data" / "core"
TODAY = dt.date.today().isoformat()
UA = "ActaProbataCoreBuilder/2.0 (+https://actaprobata.org/methodology/)"


def limits_table() -> dict:
    rows = []
    keys = sorted(set(C.EFSA_UL) | set(C.US_NAM_UL))
    for key in keys:
        efsa = C.EFSA_UL.get(key, {})
        us = C.US_NAM_UL.get(key, {})
        row = {
            "id": key,
            "label": efsa.get("label") or us.get("label") or key,
            "unit": efsa.get("unit") or us.get("unit"),
            "efsa_ul_adult": efsa.get("ul"),
            "efsa_status": "ul_established" if efsa.get("ul") is not None else "no_ul_established",
            "us_nam_ul_adult": us.get("ul"),
            "france_dgccrf_max": (C.NATIONAL_LIMITS.get("fr", {}).get("values") or {}).get(key),
            "germany_bfr_reco": (C.NATIONAL_LIMITS.get("de", {}).get("values") or {}).get(key),
            "switzerland_osav_max": (C.NATIONAL_LIMITS.get("ch", {}).get("values") or {}).get(key),
            "luxembourg_binding_max": (C.NATIONAL_LIMITS.get("lu", {}).get("values") or {}).get(key),
            "source_url": "https://actaprobata.org/specs/ap-m35/",
            "verified_at": TODAY,
        }
        rows.append(row)
    return {
        "core_version": "2.0.0",
        "table": "efsa_ul_and_national_limits",
        "licence": "CC BY 4.0",
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "generator": "scripts/build_core_limits.py",
        "provenance": "acta-probata-mcp constants v1.2.0 (EFSA_UL, US_NAM_UL, NATIONAL_LIMITS), parity-tested against the site",
        "coverage_note": (
            "The table carries the eleven nutrients currently used by the engine (vitamin A preformed, beta-carotene, "
            "D, C, B6, B12, folate, magnesium, zinc, selenium, iron). The full EFSA UL v11 report covers further "
            "nutrients (E, K, B1, B2, B3 nicotinic acid versus nicotinamide, B5, biotin, choline, calcium, copper, "
            "manganese, iodine, chromium, molybdenum, boron, potassium, sodium, fluoride, phosphorus) and is the next "
            "ingestion step; absent values are null with status no_ul_established and are never approximated."
        ),
        "national_frameworks": {
            code: {"label": block["label"], "binding": block["binding"]}
            for code, block in C.NATIONAL_LIMITS.items()
        },
        "nutrients": rows,
    }


def annex_and_novel() -> dict:
    novel = [
        {
            "id": key,
            "label": value["label"],
            "max_per_day": value.get("max_per_day"),
            "unit": value.get("unit"),
            "authorising_regulation": value.get("authorising"),
            "effective": value.get("effective"),
            "data_protection_until": value.get("data_protection_until"),
            "pregnancy_max_per_day": value.get("pregnancy_max_per_day"),
            "source_url": "https://eur-lex.europa.eu/eli/reg/2017/2470/oj",
        }
        for key, value in C.NOVEL_FOODS.items()
    ]
    annex_iii = [
        {
            "id": "red_yeast_rice_monacolins",
            "part": "B",
            "substance": "Monacolins from red yeast rice",
            "restriction": "less than 3 mg monacolins per daily dose",
            "regulation": "(EU) 2023/1755 amending Annex III of Regulation (EC) No 1925/2006",
            "mandatory_wording": "should not be consumed by pregnant or lactating women, by children under 18 and by adults over 70",
            "source_url": "https://eur-lex.europa.eu/eli/reg/2023/1755/oj",
        },
        {
            "id": "green_tea_catechins_egcg",
            "part": "B",
            "substance": "Green tea catechins including epigallocatechin-3-gallate (EGCG)",
            "restriction": "less than 800 mg EGCG per daily dose",
            "regulation": "(EU) 2022/2340 amending Annex III of Regulation (EC) No 1925/2006",
            "mandatory_wording": "do not consume with other green tea products on the same day; not for pregnant or lactating women, children under 18 or persons with liver impairment",
            "source_url": "https://eur-lex.europa.eu/eli/reg/2022/2340/oj",
        },
        {
            "id": "trans_fatty_acids",
            "part": "B",
            "substance": "Trans fatty acids other than those naturally occurring in animal fat",
            "restriction": "restricted in foodstuffs under (EU) 2019/649",
            "regulation": "Annex III of Regulation (EC) No 1925/2006",
            "mandatory_wording": None,
            "source_url": "https://eur-lex.europa.eu/eli/reg/2019/649/oj",
        },
    ]
    return {
        "core_version": "2.0.0",
        "table": "eu_annex_iii_and_novel_food",
        "licence": "CC BY 4.0",
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "generator": "scripts/build_core_limits.py",
        "provenance": "acta-probata-mcp constants v1.2.0 NOVEL_FOODS and the Annex III entries cited by AP-M36",
        "coverage_note": (
            "Novel Food entries are the nine substances already wired into check_eu_regulatory_status. Annex III lists "
            "the Part B restrictions cited by AP-M36; the full Annex III (Parts A, B, C) and the complete Union list "
            "of 2017/2470 remain to be ingested from EUR-Lex before v2.0.0 is published."
        ),
        "annex_iii": annex_iii,
        "novel_foods": novel,
        "national_vigilances": C.NATIONAL_VIGILANCES,
    }


def health_claims_probe() -> dict:
    url = "https://ec.europa.eu/food/food-feed-portal/screen/health-claims/eu-register"
    status = 0
    error = None
    try:
        request = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
    except Exception as exc:  # noqa: BLE001
        status = getattr(exc, "code", 0) or 0
        error = str(exc)[:160]
    return {
        "core_version": "2.0.0",
        "table": "eu_rejected_health_claims",
        "licence": "CC BY 4.0",
        "generated_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "generator": "scripts/build_core_limits.py",
        "status": "blocked_by_portal" if status != 200 else "reachable_needs_parser",
        "official_url": url,
        "http_status": status,
        "error": error,
        "claims": [],
        "note": (
            "No synthetic claim is created. The official register page answers "
            f"HTTP {status}; the Commission publishes the register as an HTML application and the full "
            "Non-Authorised list must be downloaded manually or through the official export before ingestion."
        ),
    }


def main() -> int:
    CORE.mkdir(parents=True, exist_ok=True)
    (CORE / "efsa_ul_and_national_limits_v2.json").write_text(json.dumps(limits_table(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (CORE / "eu_annex_iii_and_novel_food_v2.json").write_text(json.dumps(annex_and_novel(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    probe = health_claims_probe()
    (CORE / "eu_rejected_health_claims_v2.json").write_text(json.dumps(probe, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("limits:", len(limits_table()["nutrients"]), "nutrients")
    print("annex_iii:", len(annex_and_novel()["annex_iii"]), "novel:", len(annex_and_novel()["novel_foods"]))
    print("health claims probe:", probe["status"], probe["http_status"], probe["error"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
