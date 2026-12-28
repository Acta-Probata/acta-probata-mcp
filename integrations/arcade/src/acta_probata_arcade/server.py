#!/usr/bin/env python3
"""Arcade Cloud worker: the eight deterministic acta-probata-mcp tools, read-only, no authentication.

The worker is a thin wrapper. It imports the pure functions of the published package
``acta-probata-mcp==1.1.3`` (PyPI) and exposes them through ``MCPApp``. No tool performs a network
request, asks for a secret or requires an Arcade user login: every answer is a deterministic audit
of a document, never a product verdict and never medical advice.

Run locally:  python server.py            (stdio)
Deploy:        arcade deploy --entrypoint src/acta_probata_arcade/server.py
"""

import sys
from typing import Annotated, Any

from arcade_mcp_server import MCPApp
from arcade_mcp_server.metadata import Behavior, Operation, ToolMetadata
from acta_probata_mcp import __version__ as PACKAGE_VERSION
from acta_probata_mcp import tools as T

app = MCPApp(
    name="acta_probata_mcp",
    version=PACKAGE_VERSION,
    title="Acta Probata — deterministic supplement document forensics",
    instructions=(
        "Deterministic forensic tools for dietary supplement documents: free-text label parsing and audit "
        "(AP-M01, AP-M02, AP-M03, AP-M08), mineral stoichiometry (AP-M03, AP-M08), proprietary blend bounds "
        "(AP-M01), capsule fill physics (AP-M02), heavy metals and limits of quantification (AP-M05, AP-M13), "
        "European regulatory status (AP-M33, AP-M35, AP-M36), micronutrient stack audit (AP-M35) and OpenCOA "
        "document verification (AP-M04, AP-M11, AP-M15). Pure functions: no network access, no model call, no "
        "user secret. Statuses describe a document, never a product, and no answer is medical advice."
    ),
)

READ_ONLY = ToolMetadata(
    behavior=Behavior(
        operations=[Operation.READ],
        read_only=True,
        destructive=False,
        idempotent=True,
        open_world=False,
    ),
)


@app.tool(metadata=READ_ONLY)
def check_stoichiometry(
    salt_type: Annotated[str, "Mineral salt name printed on the label, e.g. magnesium bisglycinate or calcium carbonate"],
    compound_mg: Annotated[float, "Mass of the salt printed on the label, in milligrams"],
    elemental_mg: Annotated[float, "Elemental mass claimed on the label for that salt, in milligrams"],
) -> dict:
    """Compare the labelled elemental mass with the stoichiometric ceiling of a named mineral salt (AP-M03, AP-M08). Di-magnesium malate is accepted up to 23% magnesium."""
    return T.check_stoichiometry(salt_type, compound_mg, elemental_mg)


@app.tool(metadata=READ_ONLY)
def check_proprietary_blend(
    total_blend_mg: Annotated[float, "Total mass of the proprietary blend printed on the label, in milligrams"],
    ingredient_count: Annotated[int, "Number of ingredients listed in the blend, in printed order"],
    target_rank: Annotated[int, "Optional printed rank, 1 = first listed, whose strict upper bound is requested; use 0 for none"] = 0,
) -> dict:
    """Compute the strict bound a_k <= W / k for a descending proprietary blend listing (AP-M01)."""
    return T.check_proprietary_blend(total_blend_mg, ingredient_count, (target_rank or None))


@app.tool(metadata=READ_ONLY)
def check_capsule_capacity(
    total_active_mg: Annotated[float, "Counted powder mass over the whole serving, in milligrams; dry-herb equivalence statements and IU excluded"],
    capsule_count: Annotated[int, "Number of capsules per serving"],
    dosage_form: Annotated[str, "Dosage form; only hard_capsule is covered by AP-M02"] = "hard_capsule",
    capsule_size: Annotated[str, "Capsule size printed on the label: 0, 00 or 000"] = "00",
    density_profile: Annotated[str, "Bulk density assumption: standard (botanical powders) or mineral (dense mineral powders)"] = "standard",
) -> dict:
    """Compare the counted powder mass per capsule with the physical fill window volume x bulk density (AP-M02). Applies to hard capsules only."""
    return T.check_capsule_capacity(total_active_mg, capsule_count, dosage_form, capsule_size, density_profile)


@app.tool(metadata=READ_ONLY)
def check_heavy_metals_loq(
    metal: Annotated[str, "Contaminant name, e.g. lead, arsenic, cadmium, mercury"],
    daily_serving_g: Annotated[float, "Daily serving size in grams of product"],
    loq_mg_kg: Annotated[float, "Limit of quantification of the analytical method, in mg/kg"],
    result_mg_kg: Annotated[float, "Measured or declared concentration in mg/kg; use 0 when below_loq is true"] = 0.0,
    below_loq: Annotated[bool, "True when the result is reported as below the limit of quantification"] = False,
    matrix_type: Annotated[str, "Matrix family used for the reference level, e.g. standard"] = "standard",
) -> dict:
    """Compute E = concentration x serving and compare it with California Proposition 65, USP <2232>, Commission Regulation (EU) 2023/915 and the MOAH maximum levels (AP-M05, AP-M13)."""
    return T.check_heavy_metals_loq(metal, daily_serving_g, loq_mg_kg, (result_mg_kg if not below_loq and result_mg_kg else None), below_loq, matrix_type)


@app.tool(metadata=READ_ONLY)
def check_eu_regulatory_status(
    ingredient_name: Annotated[str, "Ingredient name as printed, e.g. beta-NMN, CBD, Ashwagandha"],
    daily_dose_mg: Annotated[float, "Daily dose in milligrams when the label states one; use 0 when unknown"] = 0.0,
    population: Annotated[str, "Target population: adult or minor"] = "adult",
    supply_chain_authorized: Annotated[bool, "True when the ingredient was placed on the Union market before 15 May 1997 as a food"] = False,
) -> dict:
    """Return the Union status of an ingredient: novel food ceiling, data protection, Annex III restriction or prohibition, national vigilance (AP-M33, AP-M35, AP-M36)."""
    return T.check_eu_regulatory_status(ingredient_name, (daily_dose_mg or None), population, True if supply_chain_authorized else None)


@app.tool(metadata=READ_ONLY)
def audit_micronutrient_stack(
    items: Annotated[list[dict[str, Any]], "Up to twelve products, each with its name and declared nutrients (name, dose, unit, optional form)"],
    jurisdiction: Annotated[str, "Reference jurisdiction for the national hierarchy: EU, FR, DE, LU or CH"] = "EU",
) -> dict:
    """Sum up to twelve products, convert IU, detect silent duplicates, compare with the EFSA v11 and US NAM/IOM adult upper levels, apply the national hierarchy and report interactions (AP-M35)."""
    return T.audit_micronutrient_stack(items, jurisdiction)


@app.tool(metadata=READ_ONLY)
def verify_opencoa_document(
    document: Annotated[dict[str, Any], "An OpenCOA v1.0 JSON certificate of analysis object"],
) -> dict:
    """Verify an OpenCOA v1.0.1 JSON document: scope, by-input on simple molecules, <LOQ encoding, E = LOQ x serving, ISO/IEC 17025 scope, K-YBGL versus AOAC 995.16, p-anisidine on flavoured oils."""
    return T.verify_opencoa_document(document)


@app.tool(metadata=READ_ONLY)
def parse_and_audit_label_text(
    label_text: Annotated[str, "Supplement label as printed, one ingredient per line, including the serving size line"],
    capsule_size: Annotated[str, "Capsule size printed on the label: 0, 00 or 000"] = "00",
    density_profile: Annotated[str, "Bulk density assumption: standard or mineral"] = "standard",
) -> dict:
    """Parse a supplement label written as free text and audit it: proprietary blend bounds (AP-M01), counted mass per capsule against the fill window (AP-M02), salt versus elemental mass (AP-M03, AP-M08), standardised extract percentages. Dry-herb equivalence statements and IU are not powder mass."""
    return T.parse_and_audit_label_text(label_text, capsule_size, density_profile)


if __name__ == "__main__":
    transport = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("stdio", "http") else "stdio"
    app.run(transport=transport, host="127.0.0.1", port=8000)
