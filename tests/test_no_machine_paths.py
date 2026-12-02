"""No tracked text file may carry a home path of the machine it was written on (/Users/<name>/..., /home/<name>/...).

A home path names an account and a private folder layout. Write a path repo-relative, or as ~/... when it has to leave the repo.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME_PATH = re.compile(r"(?:/Users/(?!Shared/)|/home/)[A-Za-z0-9_.-]+/")


def find_home_paths(text):
    return HOME_PATH.findall(text)


def test_the_pattern_catches_a_home_path_and_lets_a_relative_one_through():
    assert find_home_paths("ran from /Users/" + "someone/code/repo and /home/" + "ci/work")
    assert not find_home_paths("ran from results/phase-b-2026-08-14/ and ~/cache, see /Users/Shared/x")


def test_no_tracked_file_carries_a_home_path():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    hits = []
    for rel in filter(None, files):
        data = (ROOT / rel).read_bytes()
        if b"\0" in data[:8192]:
            continue
        for m in find_home_paths(data.decode("utf-8", "replace")):
            hits.append(f"{rel}: {m}")
    assert hits == []
