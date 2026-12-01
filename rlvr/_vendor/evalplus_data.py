"""The HumanEval+ / MBPP+ loaders of evalplus 0.3.1 (``evalplus/data/{humaneval,mbpp,utils}.py``), vendored.

Origin: evalplus 0.3.1 (https://github.com/evalplus/evalplus), Copyright the EvalPlus authors, Apache License 2.0
(full text in ``LICENSE.evalplus`` beside this file). Vendored on 28 Nov 2026 because the full ``evalplus`` package
cannot be installed beside ``verifiers==0.4.1``: evalplus's ``google-generativeai`` needs ``protobuf<5`` and
verifiers' ``prime-sandboxes`` needs ``protobuf>=6.31.1`` (pip: ResolutionImpossible). rlvr reads only the two
dataset loaders, so only they are kept.

Changes from upstream (the records returned are meant to be identical; ``tests/test_vendor_evalplus_data.py``
compares both datasets against the installed evalplus 0.3.1 wherever that is importable):
- One module instead of three; the code paths rlvr does not call (mini/noextreme variants, original HumanEval and
  MBPP downloads, evalperf, solution I/O, hashing helpers) are dropped.
- ``wget`` and ``tempdir`` are replaced by ``urllib.request`` and in-memory gunzip; ``appdirs.user_cache_dir`` by
  an equivalent stdlib lookup, so the cache directory is the one evalplus uses and an existing evalplus cache is
  reused.
- Added: every release file read from the cache is checked against the sha256 below before use (the files this
  repo was scored on, 14 Aug 2026). ``HUMANEVAL_OVERRIDE_PATH`` / ``MBPP_OVERRIDE_PATH`` are honoured as upstream
  does and are not hash-checked.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
import urllib.request
from typing import Dict, Iterable

HUMANEVAL_PLUS_VERSION = "v0.1.10"
MBPP_PLUS_VERSION = "v0.2.0"
HUMANEVAL_OVERRIDE_PATH = os.environ.get("HUMANEVAL_OVERRIDE_PATH", None)
MBPP_OVERRIDE_PATH = os.environ.get("MBPP_OVERRIDE_PATH", None)

# sha256 of the decompressed release jsonl, as written to the evalplus cache (not upstream; see module docstring).
RELEASE_SHA256 = {
    ("HumanEvalPlus", HUMANEVAL_PLUS_VERSION): "42526ec0e7d5f3ee0b06d6ced98f8c8bae3d76519151bfb3d36f79010645bd7f",
    ("MbppPlus", MBPP_PLUS_VERSION): "b54e762755248ca411b523c917fa9f93c07b5ff2966bf60b3917b853926a3dad",
}


def _user_cache_dir(appname: str) -> str:
    """``appdirs.user_cache_dir(appname)`` (appdirs 1.4.4) for macOS, Linux and Windows."""
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~/Library/Caches"), appname)
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        return os.path.join(base, appname, appname, "Cache")
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, appname)


CACHE_DIR = _user_cache_dir("evalplus")


def get_dataset_metadata(name: str, version: str) -> tuple[str, str]:
    assert name in ["HumanEvalPlus", "MbppPlus"], f"Unknown/unsupported dataset: {name}"
    url = f"https://github.com/evalplus/{name.lower()}_release/releases/download/{version}/{name}.jsonl.gz"
    cache_path = os.path.join(CACHE_DIR, f"{name}-{version}.jsonl")
    return url, cache_path


def make_cache(gzip_url: str, cache_path: str) -> None:
    if not os.path.exists(cache_path):
        print(f"Downloading dataset from {gzip_url}")
        with urllib.request.urlopen(gzip_url, timeout=120) as resp:  # noqa: S310 (fixed https URL)
            plus = gzip.decompress(resp.read()).decode("utf-8")
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache_path, "w") as f:
            f.write(plus)


def _check_sha256(name: str, version: str, path: str) -> None:
    expected = RELEASE_SHA256.get((name, version))
    with open(path, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != expected:
        raise ValueError(f"{path}: sha256 {got} is not the pinned {name} {version} release ({expected}); "
                         "delete the file to re-download it")


def _ready_path(name: str, version: str, override: str | None) -> str:
    if override:
        return override
    url, path = get_dataset_metadata(name, version)
    make_cache(url, path)
    _check_sha256(name, version, path)
    return path


def stream_jsonl(filename: str) -> Iterable[Dict]:
    if filename.endswith(".gz"):
        with open(filename, "rb") as gzfp:
            with gzip.open(gzfp, "rt") as fp:
                for line in fp:
                    if any(not x.isspace() for x in line):
                        yield json.loads(line)
    else:
        with open(filename, "r") as fp:
            for line in fp:
                if any(not x.isspace() for x in line):
                    yield json.loads(line)


def completeness_check(name, plus):
    for task_id, task in plus.items():
        for key in ["prompt", "contract", "canonical_solution", "base_input", "plus_input", "atol"]:
            assert key in task, f"{key} not found in {name} #{task_id}!"


def get_human_eval_plus(err_incomplete: bool = True) -> Dict[str, Dict]:
    plus_path = _ready_path("HumanEvalPlus", HUMANEVAL_PLUS_VERSION, HUMANEVAL_OVERRIDE_PATH)
    plus = {task["task_id"]: task for task in stream_jsonl(plus_path)}
    if err_incomplete:
        completeness_check("HumanEval+", plus)
    return plus


def mbpp_deserialize_inputs(task_id: str, inputs: list) -> list:
    task_id = int(task_id.split("/")[-1])
    if task_id in [2, 116, 132, 143, 222, 261, 273, 394, 399, 421, 424, 429, 470, 560, 579, 596, 616, 630, 726,
                   740, 744, 809]:
        modified_inputs = [[tuple(lst) for lst in inp] for inp in inputs]

    elif task_id in [63, 64, 70, 94, 120, 237, 272, 299, 400, 409, 417, 438, 473, 614, 780]:
        modified_inputs = [[[tuple(lst) for lst in lst_lst] for lst_lst in inp] for inp in inputs]

    elif task_id in [75, 413, 444, 753]:
        modified_inputs = [[[tuple(lst) for lst in inp[0]]] + [inp[1]] for inp in inputs]

    elif task_id == 106 or task_id == 750:
        modified_inputs = [[inp[0]] + [tuple(inp[1])] for inp in inputs]

    elif task_id == 115:
        modified_inputs = [
            [[set(item) if isinstance(item, list) and len(item) else {} for item in inp[0]]]
            for inp in inputs
        ]

    elif task_id == 124:
        modified_inputs = [(float(inp[0]), complex(inp[1])) for inp in inputs]

    elif task_id in [250, 405, 446, 617, 720, 763, 808]:
        modified_inputs = [[tuple(inp[0])] + [inp[1]] for inp in inputs]

    elif task_id in [259, 401, 445]:
        modified_inputs = [[[tuple(lst) for lst in lst_lst] for lst_lst in inp] for inp in inputs]
        modified_inputs = [[tuple(lst) for lst in inp] for inp in modified_inputs]

    elif task_id == 278:
        modified_inputs = [
            [[tuple(item) if isinstance(item, list) else item for item in inp[0]]] for inp in inputs
        ]
        modified_inputs = [[tuple(lst) for lst in inp] for inp in modified_inputs]

    elif task_id == 307:
        modified_inputs = [[tuple(inp[0])] + [inp[1], inp[2]] for inp in inputs]

    elif task_id == 722:
        modified_inputs = [[{key: tuple(value) for key, value in inp[0].items()}] + inp[1:] for inp in inputs]

    elif task_id == 252:
        modified_inputs = [[complex(inp[0])] for inp in inputs]

    elif task_id in [580, 615, 791]:

        def turn_all_list_into_tuple(inp):
            if isinstance(inp, list):
                return tuple([turn_all_list_into_tuple(item) for item in inp])
            return inp

        modified_inputs = [turn_all_list_into_tuple(inp) for inp in inputs]

    else:
        modified_inputs = inputs

    return modified_inputs


def get_mbpp_plus(err_incomplete: bool = True) -> Dict[str, Dict]:
    plus_path = _ready_path("MbppPlus", MBPP_PLUS_VERSION, MBPP_OVERRIDE_PATH)
    plus = {task["task_id"]: task for task in stream_jsonl(plus_path)}
    for task_id, task in plus.items():
        task["base_input"] = mbpp_deserialize_inputs(task_id, task["base_input"])
        task["plus_input"] = mbpp_deserialize_inputs(task_id, task["plus_input"])
    if err_incomplete:
        completeness_check("MBPP+", plus)
    return plus
