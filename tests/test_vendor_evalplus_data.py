"""rlvr._vendor.evalplus_data returns the same records as evalplus 0.3.1 itself.

rlvr.data reads its tasks through the vendored loader (the full evalplus cannot be installed beside verifiers
0.4.1). These tests run where the real evalplus 0.3.1 is installed (the lab venv) and compare every record of both
datasets with a type-aware equality: MBPP+ deserialisation turns lists into tuples, sets and complex numbers, and
plain ``==`` would not notice ``1`` vs ``1.0`` or ``True`` vs ``1``.
"""

from __future__ import annotations

import pytest

from rlvr._vendor import evalplus_data as vendored

evalplus_data = pytest.importorskip("evalplus.data")
evalplus_version = pytest.importorskip("evalplus._version")


def _same(a, b, path="") -> None:
    assert type(a) is type(b), f"{path}: {type(a).__name__} != {type(b).__name__}"
    if isinstance(a, dict):
        assert list(a.keys()) == list(b.keys()), f"{path}: keys differ"
        for k in a:
            _same(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, (list, tuple)):
        assert len(a) == len(b), f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{path}[{i}]")
    elif isinstance(a, set):
        assert a == b, f"{path}: sets differ"
    elif isinstance(a, float) and a != a:
        assert b != b, f"{path}: nan vs {b!r}"
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def test_real_evalplus_is_0_3_1():
    assert evalplus_version.__version__ == "0.3.1"


def test_versions_match_upstream():
    from evalplus.data.humaneval import HUMANEVAL_PLUS_VERSION
    from evalplus.data.mbpp import MBPP_PLUS_VERSION

    assert vendored.HUMANEVAL_PLUS_VERSION == HUMANEVAL_PLUS_VERSION
    assert vendored.MBPP_PLUS_VERSION == MBPP_PLUS_VERSION


def test_cache_dir_matches_upstream():
    from evalplus.data.utils import CACHE_DIR

    assert vendored.CACHE_DIR == CACHE_DIR


@pytest.mark.parametrize("name", ["get_human_eval_plus", "get_mbpp_plus"])
def test_records_identical_to_upstream(name):
    ours = getattr(vendored, name)()
    theirs = getattr(evalplus_data, name)()
    assert len(ours) == len(theirs) > 0
    _same(ours, theirs, name)


def test_tampered_cache_file_is_refused(tmp_path, monkeypatch):
    bad = tmp_path / "MbppPlus-v0.2.0.jsonl"
    bad.write_text('{"task_id": "Mbpp/2"}\n')
    monkeypatch.setattr(vendored, "CACHE_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="sha256"):
        vendored.get_mbpp_plus()
