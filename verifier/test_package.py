"""19608 判分包自检（pytest 黑盒）：4 态 + 1 个变异体，逐条真跑 verify.py。

用法（包根）：python3 -m pytest -q 04_verifier/test_package.py
"""
import json
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
PACK = HERE.parent
VERIFY = HERE / "verify.py"


def run_verify(app, label, tmp_path):
    out = tmp_path / ("%s.json" % label)
    proc = subprocess.run(
        [sys.executable, str(VERIFY), "--app", str(app), "--label", label, "--json", str(out)],
        capture_output=True, text=True, timeout=1800,
    )
    data = json.loads(out.read_text(encoding="utf-8"))
    return proc.returncode, data


def test_reference_passes_all():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rc, data = run_verify(PACK / "03_reference", "tp_reference", pathlib.Path(td))
    assert rc == 0
    assert data["total"] == 37
    assert data["failed"] == 0 and data["passed"] == 37


def test_initial_starter_fails_but_regression_passes():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rc, data = run_verify(PACK / "02_starter", "tp_initial", pathlib.Path(td))
    assert rc == 1
    failed_ids = [c["id"] for c in data["cases"] if not c["ok"]]
    assert data["failed"] >= 15
    for group in ("F1", "F2", "F3", "F4", "F5", "F6"):
        assert any(cid.startswith(group) for cid in failed_ids), group


def test_empty_candidate_scores_zero():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        empty = pathlib.Path(td) / "empty_app"
        empty.mkdir()
        rc, data = run_verify(empty, "tp_empty", pathlib.Path(td))
    assert rc == 1
    assert data["passed"] == 0 and data["failed"] == data["total"] == 37


def test_mutant_m1_closed_interval_is_caught():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rc, data = run_verify(PACK / "mutants" / "m1_closed_interval", "tp_m1", pathlib.Path(td))
    failed_ids = [c["id"] for c in data["cases"] if not c["ok"]]
    assert rc == 1
    assert any(cid.startswith("F1") for cid in failed_ids)


def test_variant_alt_2_full_score():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rc, data = run_verify(PACK / "variants" / "alt_2", "tp_alt2", pathlib.Path(td))
    assert rc == 0
    assert data["failed"] == 0 and data["passed"] == data["total"] == 37
