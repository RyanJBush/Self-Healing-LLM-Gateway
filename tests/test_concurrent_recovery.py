"""Regression guard for the frozen 8- and 32-request half-open recovery bursts.

Every field in evidence/concurrent-recovery-v1.json is a count, a boolean or a breaker
state computed on the simulated clock; none is run-specific (no timestamps, durations
or random IDs), so the whole record must match exactly.
"""

import json
from pathlib import Path

from gateway import concurrent_recovery

EVIDENCE = Path(__file__).resolve().parent.parent / "evidence" / "concurrent-recovery-v1.json"


def test_main_passes_and_matches_recorded_evidence(capsys):
    assert concurrent_recovery.main() == 0
    records = json.loads(capsys.readouterr().out)
    assert records == json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert [(r["requests"], r["primary_probe_calls"], r["fallback_calls"]) for r in records] == [
        (8, 1, 7),
        (32, 1, 31),
    ]
