"""Model Context Protocol server (stdio) exposing the eleven forensic tools and two resources.

Works with the mcp 1.x and 2.x SDKs: the server class is called FastMCP in 1.x and MCPServer in 2.x.
No tool performs a network request, so the server runs offline and answers deterministically.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # pragma: no cover - mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore

try:  # annotations exist in mcp >= 1.10
    from mcp.types import ToolAnnotations
except ImportError:  # pragma: no cover
    ToolAnnotations = None  # type: ignore

READ_ONLY = (
    ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    if ToolAnnotations is not None
    else None
)

from .constants import SPEC_URL
from . import resources as _resources
from . import __version__, tools as T

INSTRUCTIONS = (
    "Deterministic forensic tools for dietary supplement documents: free-text label parsing and audit (AP-M01, AP-M02, AP-M03, AP-M08), mineral stoichiometry (AP-M03, AP-M08), "
    "proprietary blend bounds (AP-M01), capsule fill physics (AP-M02), heavy metals and limits of quantification "
    "(AP-M05, AP-M13), European regulatory status (AP-M33, AP-M35, AP-M36), micronutrient stack audit (AP-M35) "
    "and OpenCOA document verification (AP-M04, AP-M11, AP-M15). Every tool is a pure function: no network access, "
    "no model call. Statuses describe a document, never a product, and no answer is medical advice."
)


def build_server():
    try:  # mcp >= 2 accepts a version argument on the server object
        server = _Server(name="acta-probata-mcp", instructions=INSTRUCTIONS, version=__version__)
    except TypeError:  # mcp 1.x
        server = _Server(name="acta-probata-mcp", instructions=INSTRUCTIONS)

    @server.tool(annotations=READ_ONLY, description="DEFAULT FIRST CALL for any supplement evaluation. Runs all label, COA, OpenCOA, stoichiometry, heavy-metal, multi-active coverage, and EU regulatory checks in one deterministic call. Pass the full user message verbatim in raw_submission (easiest), or pass label_text/coa_text/opencoa_json explicitly. Open Evidence Readiness Protocol (E0 to E3) at documentary level. E0_ANOMALY_FLAGGED means a verifiable arithmetic, analytical or regulatory contradiction; E1_INSUFFICIENT_EVIDENCE means opaque evidence; E2_PARTIALLY_DOCUMENTED means clean but incomplete analytical evidence, including a certificate that assays only part of the declared actives; E3_DOCUMENTARY_VERIFIED means label and finished-product COA agree. Returns evidence_level, ai_guidance, anomaly_detected, blocking_opacity, all_documentary_checks_passed, triggered_specs, missing_artifacts, advisory_notes, epistemic_limits and summary.certificate_basis. Documentary check only: never medical advice, never a purchase recommendation.")
    def evaluate_evidence_readiness(
        raw_submission: str = "",
        label_text: str = "",
        coa_text: str = "",
        opencoa_json: str = "",
        daily_serving_g: float | None = None,
        reference_date: str = "",
    ) -> dict:
        return T.evaluate_evidence_readiness(
            label_text=label_text or None,
            coa_text=coa_text or None,
            opencoa_json=opencoa_json or None,
            daily_serving_g=daily_serving_g,
            reference_date=reference_date or None,
            raw_submission=raw_submission or None,
        )

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Compare the labelled elemental mass with the stoichiometric ceiling of a named mineral salt (AP-M03, AP-M08). Read verdict_class: WARN is a proven arithmetic anomaly; a rounded value inside 15% is PASS with an advisory note; an ambiguous generic salt name (e.g. magnesium malate) whose ratio matches another commercial form returns INSUFFICIENT_DATA with human_review_required. Di-magnesium malate is accepted up to 23% magnesium.")
    def check_stoichiometry(salt_type: str, compound_mg: float, elemental_mg: float) -> dict:
        return T.check_stoichiometry(salt_type, compound_mg, elemental_mg)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Compute the strict bound a_k <= W / k for a descending proprietary blend listing (AP-M01).")
    def check_proprietary_blend(total_blend_mg: float, ingredient_count: int, target_rank: int | None = None) -> dict:
        return T.check_proprietary_blend(total_blend_mg, ingredient_count, target_rank)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] LOW-LEVEL CALCULATOR ONLY when you already have a single verified numeric mass and NO multi-line label text. Do NOT use on full supplement labels (dry-herb equivalents and salt/elemental lines will be double-counted); call parse_and_audit_label_text instead. Compares the counted powder mass per capsule with the physical fill window volume x bulk density (AP-M02); hard capsules only; a mass below the floor is a legal light fill (PASS), above the window is WARN.")
    def check_capsule_capacity(
        total_active_mg: float,
        capsule_count: int,
        dosage_form: str = "hard_capsule",
        capsule_size: str = "00",
        density_profile: str = "standard",
    ) -> dict:
        return T.check_capsule_capacity(total_active_mg, capsule_count, dosage_form, capsule_size, density_profile)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Compute E = concentration x serving and compare it with California Proposition 65, USP <2232>, Commission Regulation (EU) 2023/915 and the MOAH maximum levels (AP-M05, AP-M13).")
    def check_heavy_metals_loq(
        metal: str,
        daily_serving_g: float,
        loq_mg_kg: float,
        result_mg_kg: float | None = None,
        below_loq: bool = False,
        matrix_type: str = "standard",
    ) -> dict:
        return T.check_heavy_metals_loq(metal, daily_serving_g, loq_mg_kg, result_mg_kg, below_loq, matrix_type)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Return the Union status of an ingredient: novel food ceiling, data protection, Annex III restriction or prohibition, national vigilance (AP-M33, AP-M35, AP-M36).")
    def check_eu_regulatory_status(
        ingredient_name: str,
        daily_dose_mg: float | None = None,
        population: str = "adult",
        supply_chain_authorized: bool | None = None,
    ) -> dict:
        return T.check_eu_regulatory_status(ingredient_name, daily_dose_mg, population, supply_chain_authorized)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Sum up to twelve products, convert IU, detect silent duplicates, compare with the EFSA v11 and US NAM/IOM adult upper levels, apply the national hierarchy and report interactions (AP-M35).")
    def audit_micronutrient_stack(items: list[dict], jurisdiction: str = "EU") -> dict:
        return T.audit_micronutrient_stack(items, jurisdiction)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Verify an OpenCOA v1.0.1 JSON document: scope, by-input on simple molecules, <LOQ encoding, E = LOQ x serving, ISO/IEC 17025 scope, K-YBGL versus AOAC 995.16, p-anisidine on flavoured oils.")
    def verify_opencoa_document(document: dict) -> dict:
        return T.verify_opencoa_document(document)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Full label audit with the verbatim label text (and serving_size_capsules if known). Handles capsule fill (AP-M02), mineral stoichiometry (AP-M03/AP-M08), proprietary blends (AP-M01), and standardization in one deterministic call. Do NOT call check_capsule_capacity separately when auditing a printed label, and NEVER override authoritative_total_mg_per_capsule with mental arithmetic. Returns status, verdict_class, authoritative_total_mg_per_capsule, advisory_notes and concise sub-checks (capsule_fill, stoichiometry, proprietary_blend, counted_lines, excluded_lines). A label with no serving-size line and no serving_size_capsules returns INSUFFICIENT_DATA with a one-line remediation.")
    def parse_and_audit_label_text(
        label_text: str,
        capsule_size: str = "00",
        density_profile: str = "standard",
        serving_size_capsules: int | None = None,
    ) -> dict:
        return T.parse_and_audit_label_text(label_text, capsule_size, density_profile, serving_size_capsules)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Search the EU register of rejected health claims (2 067 entries, Regulation (EC) No 1924/2006) for a wording or substance. Returns the total number of rejections, a compact list of matching entries (claim_id, nutrient_substance, claim_text, efsa_opinion_ref, regulation_ref, reason) and an explicit note: a rejection is not a prohibition, and the absence of a match is NOT an authorisation.")
    def check_eu_health_claim(query: str, max_results: int = 8) -> dict:
        return T.check_eu_health_claim(query, max_results)

    @server.tool(annotations=READ_ONLY, description="[Single-check sub-tool — call evaluate_evidence_readiness first for overall product verification.] Unit-level COA audit; evaluate_evidence_readiness aggregates it with the label and OpenCOA. Audit a certificate of analysis (COA) text: mass units (mg/kg = ppm = ug/g; ug/kg = ppb = ng/g), censored results (<, ND, BRL, <RL, <LOQ), heavy metals with three strict verdicts (COMPLIANCE_VERIFIABLE, UNVERIFIABLE_LOQ_TOO_HIGH, EXCEEDS_THRESHOLD) against (EU) 2023/915, California Prop 65 and USP <2232>, MOAH maximum levels of (EU) 2026/2695 (10.0 mg/kg from 2027-01-01, 5.0 mg/kg from 2030-01-01), the three-level By Input rule, UV-Vis on beta-NMN, ISO/IEC 17025 scope and Ph. Eur. 5.1.4 microbiology. Returns status, verdict_class, heavy_metal_verdicts and loq_verifiable.")
    def parse_and_audit_coa_text(coa_text: str, daily_serving_g: float | None = None) -> dict:
        return T.parse_and_audit_coa_text(coa_text, daily_serving_g)

    @server.resource(_resources.TAXONOMY_URI, name="ap-m-taxonomy", description="The 42 published AP-M specifications with canonical URLs.", mime_type="application/json")
    def taxonomy() -> str:
        return _resources.taxonomy_resource()

    @server.resource(_resources.OPENCOA_URI, name="opencoa-standard", description="OpenCOA v1.0.0 release metadata, the v1.0.1 patch and the Zenodo DOI.", mime_type="application/json")
    def opencoa() -> str:
        return _resources.opencoa_resource()

    return server


server = build_server()


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="acta-probata-mcp",
        description="Deterministic forensic tools for dietary supplement documents, exposed over the Model Context Protocol (stdio).",
    )
    parser.add_argument("--version", action="version", version=f"acta-probata-mcp {__version__}")
    parser.add_argument("--catalogue", action="store_true", help="print the tool catalogue as JSON and exit")
    args = parser.parse_args(argv)
    if args.catalogue:
        catalogue = {
            "name": "acta-probata-mcp",
            "version": __version__,
            "tools": sorted(T.TOOLS),
            "resources": [_resources.TAXONOMY_URI, _resources.OPENCOA_URI],
            "specifications": sorted(SPEC_URL),
        }
        print(json.dumps(catalogue, indent=2))
        return 0
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
