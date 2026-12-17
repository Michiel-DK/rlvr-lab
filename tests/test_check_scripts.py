"""The two ported check scripts run against the committed public results and exit 0."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)


def test_check_pays_rederives_the_committed_rows(tmp_path):
    out = tmp_path / "summary.json"
    r = run("scripts/check_check_pays.py", *map(str, sorted((ROOT / "results/check-pays").glob("*.jsonl"))), "--json", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check_check_pays: OK. 3 file(s) re-derived from their rows" in r.stdout
    assert "| c-a | 5.56 | [2.47, 9.26] |" in r.stdout  # 4B model, READOUT.md
    # spend fields are removed from the public rows, so the dollar column reads 0.0
    assert " | 0.0 | " in r.stdout


def test_phase_b_replay_rederives_the_committed_results():
    r = run("scripts/check_phase_b_replay.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 failure(s)" in r.stdout
    assert r.stdout.count("\nok ") + r.stdout.startswith("ok ") >= 80
