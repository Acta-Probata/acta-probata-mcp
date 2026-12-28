"""ReDoS hardening: adversarial 20 kB payloads stay linear (CPU time) in Python and in JavaScript."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from acta_probata_mcp import tools as T

ROOT = Path(__file__).resolve().parents[1]
SITE = Path("/root/actaprobata-site")

PAYLOADS = {
    "repetitive_line": "A" * 20000,
    "scientific_notation": ("1." + "0" * 5000 + "e-5 " * 4) + "1.23x10^" * 2260,
    "opencoa_malformed": '{"opencoa_version":"1.0.0","assays":[' + '{"analyte":"Zinc","label_claim":10,' * 600 + "]",
    "metals_repetitive": "Lead (Pb) 0.10 mg/kg, Arsenic (As) 0.20 mg/kg, Cadmium (Cd) 0.01 mg/kg, Mercury (Hg) 0.002 mg/kg; " * 260,
}

JS_PROBE = r"""
import { evaluateEvidenceReadiness } from './src/lib/evidence-gate.mjs';
const payloads = JSON.parse(process.env.H3_PAYLOADS);
evaluateEvidenceReadiness({ labelText: 'Serving size: 1 capsule\nZinc 5 mg' });
let worst = 0;
for (const [name, body] of Object.entries(payloads)) {
  for (const field of ['coaText', 'rawSubmission']) {
    let best = Infinity;
    for (let i = 0; i < 3; i += 1) {
      const cpu0 = process.cpuUsage();
      evaluateEvidenceReadiness({ [field]: body });
      const cpu = process.cpuUsage(cpu0);
      best = Math.min(best, (cpu.user + cpu.system) / 1000);
    }
    if (best > worst) worst = best;
  }
}
console.log(worst.toFixed(2));
"""


def cpu_ms(fn, repeats: int = 7) -> float:
    best = float("inf")
    for _ in range(repeats):
        started = time.process_time()
        fn()
        best = min(best, (time.process_time() - started) * 1000)
    return best


def test_coa_sci_regex_is_linear_on_twenty_kilobytes():
    noisy = "A" * 20000 + "\n" + "Lead (Pb) 0.10 mg/kg, lot FIN-1, 2026-12-01, ISO/IEC 17025 " + "9" * 2000
    assert cpu_ms(lambda: T._COA_SCI.search(noisy), 5) < 5
    assert T._coa_sci(T._COA_SCI.search("1.5e3 mg/kg")) == 1500.0
    assert T._coa_sci(T._COA_SCI.search("2.5 x 10^3 mg/kg")) == 2500.0
    assert T._coa_sci(T._COA_SCI.search("4,0 10^2 mg/kg")) == 400.0


@pytest.mark.parametrize("name", sorted(PAYLOADS))
def test_adversarial_payloads_stay_under_twenty_milliseconds(name):
    body = PAYLOADS[name]
    assert len(body) >= 20000
    T.evaluate_evidence_readiness(label_text="Serving size: 1 capsule\nZinc 5 mg")
    for field in ("coa_text", "raw_submission"):
        ms = cpu_ms(lambda: T.evaluate_evidence_readiness(**{field: body}))
        assert ms < 20, f"{name} {field} took {ms:.2f} ms of CPU"


def test_javascript_mirror_stays_under_twenty_milliseconds():
    if not (SITE / "src/lib/evidence-gate.mjs").exists():
        pytest.skip("site repository not present")
    import os

    env = {**os.environ, "H3_PAYLOADS": json.dumps(PAYLOADS)}
    out = subprocess.run(["node", "--input-type=module", "-e", JS_PROBE], cwd=SITE, capture_output=True,
                         text=True, check=True, env=env)
    worst = float(out.stdout.strip().splitlines()[-1])
    assert worst < 20, f"JavaScript mirror took {worst:.2f} ms of CPU"
