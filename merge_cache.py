#!/usr/bin/env python3
"""Resolve a git merge conflict in cache.json by taking the union of both sides.

run_on_pi.sh calls this when cache.json changed both on the Pi and on GitHub
(usually: a Pi push failed, then the backup GitHub workflow ran and pushed its
own cache). Every entry in the cache is a list that only ever grows (case IDs
reported, search terms run), so the union of the two sides loses nothing.

Reads "ours" and "theirs" from git's merge stages and writes cache.json.
Exits non-zero, leaving cache.json alone, if either side can't be read.
"""
import json
import subprocess
import sys
from pathlib import Path

CACHE = Path(__file__).parent / "cache.json"


def side(stage):
    out = subprocess.run(["git", "show", f":{stage}:cache.json"],
                         cwd=CACHE.parent, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def union(ours, theirs):
    merged = {}
    for key in sorted(set(ours) | set(theirs)):
        merged[key] = sorted(set(ours.get(key, [])) | set(theirs.get(key, [])))
    return merged


def main():
    try:
        ours, theirs = side(2), side(3)
    except Exception as e:
        print(f"merge_cache: could not read both sides of cache.json: {e}", file=sys.stderr)
        return 1
    with open(CACHE, "w") as f:
        json.dump(union(ours, theirs), f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
