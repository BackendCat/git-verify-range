#!/usr/bin/python3 -I
"""Use the public fixtures of releases.py. No release key is granted."""

from collections import Counter
from pathlib import Path
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
counts = Counter()
for line in Path(__file__).with_name("releases.txt").read_text().splitlines():
    project, _, _, base, tip = line.split()
    repo = project.split("/")[1] + ".git"
    interval = base + ".." + tip
    run = subprocess.run([ROOT / "gitrange", interval, "--json", "--repo", repo,
                          "--allow-clean-merges", "--signers", "release",
                          "--openpgp-keyring", "web.gpg", "--openpgp-signer", "A" * 40],
                         capture_output=True, timeout=100)
    report = json.loads(run.stdout)
    assert run.returncode == 1 and report["complete"] and not report["approved"], report.get("error")
    reference = subprocess.check_output(["git", "-C", repo, "rev-list", interval]).decode().splitlines()
    assert sorted(row["oid"] for row in report["commits"]) == sorted(reference)
    sample = Counter()
    for row in report["commits"]:
        replay = row.get("replay", {}).get("status")
        assert not row["allowed"] and row["accepted"] == (replay == "clean")
        if replay:
            sample[replay] += 1
        if "gnupg" in row:
            sample[row["gnupg"]["status"]] += 1
        if "hint" in row:
            sample["hints"] += 1
    print(project, dict(sample), flush=True)
    counts.update(sample)
print(counts)
