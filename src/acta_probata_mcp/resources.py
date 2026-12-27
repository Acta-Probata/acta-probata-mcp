"""Read-only MCP resources: the AP-M taxonomy map and the OpenCOA standard metadata.

Both resources are static: no network request is made at runtime. They give an agent the list of the
42 published specifications (with canonical URLs) and the version metadata of the OpenCOA standard.
"""

from __future__ import annotations

import json

from .constants import SITE

TAXONOMY = {
    "AP-M01": {"pillar": "P1", "title": "Opaque Proprietary Blends & Minimum-Bound Concentration", "canonical_url": "https://actaprobata.org/specs/ap-m01/"},
    "AP-M02": {"pillar": "P1", "title": "Sub-Clinical Dosing & Capsule Fill-Volume Physics", "canonical_url": "https://actaprobata.org/specs/ap-m02/"},
    "AP-M03": {"pillar": "P1", "title": "Buffered & Oxide-Spiked Chelated Minerals (Stoichiometric Inflation)", "canonical_url": "https://actaprobata.org/specs/ap-m03/"},
    "AP-M04": {"pillar": "P2", "title": "Assay Omission & Unverified By-Input Certificates of Analysis", "canonical_url": "https://actaprobata.org/specs/ap-m04/"},
    "AP-M05": {"pillar": "P2", "title": "Insensitive Contaminant LOQ Thresholds (Unprovable Heavy-Metal Compliance)", "canonical_url": "https://actaprobata.org/specs/ap-m05/"},
    "AP-M06": {"pillar": "P3", "title": "Citation Laundering (Preclinical Inflation & Borrowed Ingredient Claims)", "canonical_url": "https://actaprobata.org/specs/ap-m06/"},
    "AP-M07": {"pillar": "P1", "title": "Unstandardized Extraction Ratios (\"10:1 / 20:1\") & Carrier Excipient Dilution", "canonical_url": "https://actaprobata.org/specs/ap-m07/"},
    "AP-M08": {"pillar": "P1", "title": "Compound Salt Weight vs. Elemental Labeling & Stereoisomer Dilution", "canonical_url": "https://actaprobata.org/specs/ap-m08/"},
    "AP-M09": {"pillar": "P1", "title": "Borrowed Ingredient Science (Generic Substitutions Citing Patented Trials)", "canonical_url": "https://actaprobata.org/specs/ap-m09/"},
    "AP-M10": {"pillar": "P1", "title": "The \"100% Natural / Organic\" Purity Fallacy", "canonical_url": "https://actaprobata.org/specs/ap-m10/"},
    "AP-M11": {"pillar": "P2", "title": "Raw-Material Supplier COAs Presented as Finished-Batch Testing", "canonical_url": "https://actaprobata.org/specs/ap-m11/"},
    "AP-M12": {"pillar": "P2", "title": "UV-Vis Spectrophotometry Inflation vs. HPLC/UPLC Assay", "canonical_url": "https://actaprobata.org/specs/ap-m12/"},
    "AP-M13": {"pillar": "P2", "title": "Missing Contaminant Speciation, MOAH Omissions & Expired Certificates (>18 Months)", "canonical_url": "https://actaprobata.org/specs/ap-m13/"},
    "AP-M14": {"pillar": "P2", "title": "White-Label Contract Catalogs Marketed as Proprietary R&D", "canonical_url": "https://actaprobata.org/specs/ap-m14/"},
    "AP-M15": {"pillar": "P2", "title": "Dry-Labbing, Undisclosed PDF Redactions & Unaccredited Lab Claims", "canonical_url": "https://actaprobata.org/specs/ap-m15/"},
    "AP-M16": {"pillar": "P2", "title": "Botanical Adulteration (Wrong Plant Part, Spent Marc & DNA Barcoding vs. HPTLC)", "canonical_url": "https://actaprobata.org/specs/ap-m16/"},
    "AP-M17": {"pillar": "P2", "title": "Protein Amino Spiking, \"Mycelium on Grain\" Starch Dilution & Hidden Adulterants", "canonical_url": "https://actaprobata.org/specs/ap-m17/"},
    "AP-M18": {"pillar": "P3", "title": "Uncontrolled Consumer Surveys Marketed as \"Clinical Studies\"", "canonical_url": "https://actaprobata.org/specs/ap-m18/"},
    "AP-M19": {"pillar": "P3", "title": "Predatory Journals, Unreviewed Preprints & Unrealistic Onset Timelines", "canonical_url": "https://actaprobata.org/specs/ap-m19/"},
    "AP-M20": {"pillar": "P3", "title": "Bioavailability Multipliers (\"20x\u2013100x Absorption\") from In Vitro or Conjugated-AUC Models", "canonical_url": "https://actaprobata.org/specs/ap-m20/"},
    "AP-M21": {"pillar": "P3", "title": "Pre-Analytical Biases in Single-Blood-Draw \"Personalized\" Supplement Algorithms", "canonical_url": "https://actaprobata.org/specs/ap-m21/"},
    "AP-M22": {"pillar": "P3", "title": "Epigenetic Biological-Age Clocks & Unvalidated Surrogate Endpoints (\"-12 Years\")", "canonical_url": "https://actaprobata.org/specs/ap-m22/"},
    "AP-M23": {"pillar": "P3", "title": "Intravenous NAD+ Pharmacokinetics & Direct-to-Consumer DNA/Microbiome Upsells", "canonical_url": "https://actaprobata.org/specs/ap-m23/"},
    "AP-M24": {"pillar": "P3", "title": "Ghost Advisory Boards, Specialty Mismatch & Paid Practitioner Endorsements", "canonical_url": "https://actaprobata.org/specs/ap-m24/"},
    "AP-M25": {"pillar": "P4", "title": "Unverified \"Dry Liposomal\" Powders Without Vesicle Characterization (TEM/DLS/EE%)", "canonical_url": "https://actaprobata.org/specs/ap-m25/"},
    "AP-M26": {"pillar": "P4", "title": "Sublingual Molecular-Weight Barrier (>500 Da) & Gummy Thermal/Water-Activity Degradation", "canonical_url": "https://actaprobata.org/specs/ap-m26/"},
    "AP-M27": {"pillar": "P4", "title": "Fasted Malabsorption of Poorly Water-Soluble Lipophilic Actives (BCS Class II/IV & INFOGEST)", "canonical_url": "https://actaprobata.org/specs/ap-m27/"},
    "AP-M28": {"pillar": "P4", "title": "Solid-State Chemical Incompatibilities (Micro-pH, Hygroscopicity, Redox & Maillard)", "canonical_url": "https://actaprobata.org/specs/ap-m28/"},
    "AP-M29": {"pillar": "P4", "title": "Probiotic Viability Claims (\"CFU at Time of Manufacture\") & Missing Strain Designations", "canonical_url": "https://actaprobata.org/specs/ap-m29/"},
    "AP-M30": {"pillar": "P4", "title": "Unreported Lipid Oxidation in Omega-3 & Marine Oils (PV, p-AV & TOTOX)", "canonical_url": "https://actaprobata.org/specs/ap-m30/"},
    "AP-M31": {"pillar": "P4", "title": "High-WVTR Packaging, Multi-Layer \"Kraft\" Greenwashing & 40 \u00b0C Supply-Chain Thermal Abuse", "canonical_url": "https://actaprobata.org/specs/ap-m31/"},
    "AP-M32": {"pillar": "P4", "title": "UV Photodegradation in Clear Containers & Missing Real-Time Stability (T0 vs. M+12/M+24)", "canonical_url": "https://actaprobata.org/specs/ap-m32/"},
    "AP-M33": {"pillar": "P5", "title": "Cross-Border Regulatory Arbitrage (Unauthorized EU Novel Foods & US Claims Served to EU Buyers)", "canonical_url": "https://actaprobata.org/specs/ap-m33/"},
    "AP-M34": {"pillar": "P5", "title": "\"FDA-Registered Facility\" Illusions, Warehouse GMP Claims & Self-Notification Loopholes (DSHEA NDI / Japan FFC)", "canonical_url": "https://actaprobata.org/specs/ap-m34/"},
    "AP-M35": {"pillar": "P5", "title": "Silent Multi-Bottle Upper-Limit (UL) Accumulation & the \"% NRV\" Paradox", "canonical_url": "https://actaprobata.org/specs/ap-m35/"},
    "AP-M36": {"pillar": "P5", "title": "The \"Zero Side Effects\" Fallacy, CYP450/P-gp Interactions & Restricted Botanicals (EU Annex III)", "canonical_url": "https://actaprobata.org/specs/ap-m36/"},
    "AP-M37": {"pillar": "P5", "title": "Unauthorized Medical Claims, \"On-Hold\" Botanical Claims & Split-Post Influencer Laundering", "canonical_url": "https://actaprobata.org/specs/ap-m37/"},
    "AP-M38": {"pillar": "P6", "title": "Manufactured Authority: Unpatented \"\u2122\" Complexes, Origin Halos & the \"Pharmacy Halo\"", "canonical_url": "https://actaprobata.org/specs/ap-m38/"},
    "AP-M39": {"pillar": "P6", "title": "Pay-to-Play Media Badges (\"As Seen In\"), Licensed Awards & Undisclosed Affiliate Rankings", "canonical_url": "https://actaprobata.org/specs/ap-m39/"},
    "AP-M40": {"pillar": "P6", "title": "Review Ecosystem Distortion (Day-7 Solicitation, Incentivized Reviews, AI Generation & Selective Suppression)", "canonical_url": "https://actaprobata.org/specs/ap-m40/"},
    "AP-M41": {"pillar": "P6", "title": "Subscription Lock-In Dark Patterns, Asymmetric Cancellation & True 90-Day Clinical-Dose Cost", "canonical_url": "https://actaprobata.org/specs/ap-m41/"},
    "AP-M42": {"pillar": "P6", "title": "Narrative Pricing, Reference-Price Inflation (Omnibus 30-Day Rule), Permanent Discounts & Covert Shrinkflation", "canonical_url": "https://actaprobata.org/specs/ap-m42/"},
}

OPENCOA_STANDARD = {
    "name": "OpenCOA",
    "release_archived": "1.0.0",
    "validator_patch": "1.0.1",
    "next_minor": "1.1.0",
    "doi": "10.5281/zenodo.25690121",
    "concept_doi": "10.5281/zenodo.25690120",
    "schema_url": f"{SITE}/schemas/opencoa-v1.0.schema.json",
    "canonical_url": f"{SITE}/standards/opencoa/",
    "rules": [
        "required",
        "scope",
        "assay",
        "loq",
        "censored",
        "exposure",
        "accreditation",
        "sha256",
    ],
    "versioning_note": (
        "OpenCOA v1.0.0 is the archived release (DOI 10.5281/zenodo.25690121). The v1.0.1 patch updates the "
        "validator and the rules without changing a conforming document: left-censored results encoded as null "
        "with qualifier '<LOQ', exposure E = LOQ x serving, accreditation scope fields. v1.1.0 is the next minor "
        "release and will add the Ed25519 signature and the .well-known/opencoa.json discovery document."
    ),
}

TAXONOMY_URI = "actaprobata://taxonomy/ap-m"
OPENCOA_URI = "actaprobata://standards/opencoa"


def taxonomy_resource() -> str:
    """JSON text of the 42 published AP-M identifiers."""
    payload = {
        "count": len(TAXONOMY),
        "published": len(TAXONOMY),
        "scheduled": 0,
        "source": f"{SITE}/api/v1/taxonomy.json",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "specifications": [
            {"id": key, "pillar": value["pillar"], "title": value["title"], "canonical_url": value["canonical_url"]}
            for key, value in TAXONOMY.items()
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def opencoa_resource() -> str:
    """JSON text of the OpenCOA standard metadata."""
    return json.dumps(OPENCOA_STANDARD, indent=2, ensure_ascii=False)
