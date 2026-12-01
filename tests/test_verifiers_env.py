"""Lane verifiers-env: the check, the MBPP port's parser, the shim and the split (offline, no model, no verifiers import).

The package's own tests (they need verifiers) are in environments/rlvr_codegen/tests and run in a virtualenv with verifiers==0.4.1
installed (see environments/rlvr_codegen/README.md).
"""
from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "verifiers_env_upstream"))

import check_verifiers_env as chk  # noqa: E402

RESULTS = ROOT / "results" / "verifiers-env-2026-11-26"
TASKSET = ROOT / "environments" / "rlvr_codegen" / "rlvr_codegen" / "taskset.py"
needs_results = pytest.mark.skipif(not (RESULTS / "summary.json").exists(), reason="replay results not committed")


def _copy_results(tmp_path: Path) -> Path:
    d = tmp_path / "r"
    shutil.copytree(RESULTS, d)
    return d


def _run_check(d: Path, monkeypatch) -> int:
    monkeypatch.setattr(sys, "argv", ["check_verifiers_env.py", "--dir", str(d)])
    return chk.main()


@needs_results
def test_check_passes_on_committed_results(monkeypatch):
    assert _run_check(RESULTS, monkeypatch) == 0


def _flip(d: Path, ds: str, pred, mutate) -> None:
    p = d / f"rows-{ds}.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines()]
    for r in rows:
        if pred(r):
            mutate(r)
            break
    else:
        raise AssertionError("no row to flip")
    p.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


@needs_results
def test_check_fails_on_one_flipped_prime_verdict(tmp_path, monkeypatch):
    d = _copy_results(tmp_path)
    _flip(d, "humaneval", lambda r: r["b"]["status"] == "scored" and r["b"]["reward"] == 0.0,
          lambda r: r["b"].__setitem__("reward", 1.0))
    assert _run_check(d, monkeypatch) == 1


@needs_results
def test_check_fails_on_one_flipped_port_category(tmp_path, monkeypatch):
    d = _copy_results(tmp_path)
    _flip(d, "mbpp", lambda r: r["a"]["by_policy"]["evalplus"]["category"] == chk.GAP,
          lambda r: r["a"]["by_policy"]["evalplus"].__setitem__("category", chk.BOTH_PASS))
    assert _run_check(d, monkeypatch) == 1


@needs_results
def test_check_fails_when_readme_lessons_row_is_edited(tmp_path, monkeypatch):
    d = _copy_results(tmp_path)
    readme = (d / "README.md").read_text()
    row = json.loads((d / "summary.json").read_text())["lessons_row"]
    assert row in readme
    edited = row.replace("pays 15/15 of the visible-only passes", "pays 14/15 of the visible-only passes")
    assert edited != row
    (d / "README.md").write_text(readme.replace(row, edited))
    assert _run_check(d, monkeypatch) == 1


def test_wilson_matches_known_interval():
    w = chk.wilson(15, 123)
    assert (round(w["lo"], 5), round(w["hi"], 5)) == (0.07531, 0.19149)  # docs: Phase C HumanEval gap CI


def test_mbpp_port_extract_code_reads_the_adapter_back():
    from prime_rewards import fence, mbpp_extract_code

    program = '"""\nWrite a function.\n"""\nimport math\ndef f(x):\n    return math.floor(x)\n'
    assert mbpp_extract_code(fence(program)) == program.strip()
    # upstream semantics: no python fence, or a fence without a def, parses to "" (scored 0.0)
    assert mbpp_extract_code("def f(x):\n    return x") == ""
    assert mbpp_extract_code("```python\nx = 1\n```") == ""


def test_verify_shim_diff_touches_only_the_kill_path():
    diff = (ROOT / "scripts" / "verifiers_env_upstream" / "verify.diff").read_text()
    removed = [ln[1:].strip() for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    assert removed == ["if worker.is_alive():", "worker.kill()", "worker.join()",
                       'print(json.dumps({"passed": passed}))']


def test_taskset_exclusions_equal_phase_c_sampler():
    src = (ROOT / "scripts" / "run_phase_c_sample.py").read_text()
    default = next(n.value.value for n in ast.walk(ast.parse(src))
                   if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "DEFAULT_EXCLUDE_TASKS")
    tree = ast.parse(TASKSET.read_text())
    excl = next(n.value for n in ast.walk(tree)
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "EXCLUDE_TASKS")
    assert tuple(ast.literal_eval(excl)) == tuple(default.split(","))


def test_split_minus_exclusions_is_379_train_161_heldout():
    sys.path.insert(0, str(ROOT))
    from rlvr.data import load_split

    s = load_split(ROOT / "data" / "splits" / "split_v1.json")
    excl = {"HumanEval/83", "Mbpp/255"}
    assert sum(len([t for t in s.train[ds] if t not in excl]) for ds in ("humaneval", "mbpp")) == 379
    assert sum(len([t for t in s.heldout[ds] if t not in excl]) for ds in ("humaneval", "mbpp")) == 161


# --- package layout (lane lab-rlvr-verifiers-env-installable) ---------------------------------------------------

PKG = ROOT / "environments" / "rlvr_codegen"


def test_packaged_split_is_a_byte_copy_of_the_frozen_split():
    """The wheel ships rlvr_codegen/data/split_v1.json; it must stay identical to data/splits/split_v1.json."""
    assert (PKG / "rlvr_codegen" / "data" / "split_v1.json").read_bytes() == \
        (ROOT / "data" / "splits" / "split_v1.json").read_bytes()


def test_package_declares_no_evalplus_and_bundles_rlvr():
    """evalplus cannot co-install with verifiers 0.4.1 (protobuf); rlvr is force-included from the checkout."""
    import tomllib

    meta = tomllib.loads((PKG / "pyproject.toml").read_text())
    deps = meta["project"]["dependencies"]
    assert not [d for d in deps if d.lower().startswith("evalplus")], deps
    assert meta["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"] == {"../../rlvr": "rlvr"}
    assert (PKG / "../../rlvr/__init__.py").resolve() == (ROOT / "rlvr" / "__init__.py").resolve()


def test_rlvr_imports_no_evalplus_module():
    """rlvr's own modules read the datasets through rlvr._vendor, never the evalplus package."""
    for path in (ROOT / "rlvr").rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not [n for n in names if n == "evalplus" or n.startswith("evalplus.")], f"{path}: {names}"
