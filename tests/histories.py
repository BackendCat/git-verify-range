#!/usr/bin/python3 -I
"""Compare independent Git decisions and CLI reports on reproducible random DAG shapes."""

from collections import Counter
from pathlib import Path
import argparse
import json
import random
import shutil
import subprocess
import tempfile

TOOL = Path(__file__).resolve().parents[1] / "gitrange"
STATES = {"allowed": "G", "unlisted": "U", "unsigned": "N", "invalid": "B"}


class Fixture:
    def __init__(self, root, algorithm):
        self.path = root / algorithm
        self.path.mkdir()
        self.key = self.path / "builder"
        self.other = self.path / "reviewer"
        self.policy = self.path / "release"
        self.env = dict(PATH="/usr/bin:/bin", HOME=str(self.path), LC_ALL="C",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                        GIT_TERMINAL_PROMPT="0")
        for role in ("AUTHOR", "COMMITTER"):
            self.env[f"GIT_{role}_NAME"] = "Fixture"
            self.env[f"GIT_{role}_EMAIL"] = "unrelated@example.invalid"
            self.env[f"GIT_{role}_DATE"] = "1700000000 +0000"
        for key in (self.key, self.other):
            self.run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "fixture", "-f", key)
        self.policy.write_text('release namespaces="git" ' + self.key.with_suffix(".pub").read_text())
        self.git("init", "-q", "-b", "main", "--object-format=" + algorithm)
        self.git("config", "gpg.format", "ssh")
        self.git("config", "gpg.ssh.allowedSignersFile", self.policy)
        self.git("config", "user.signingkey", self.key)
        self.tree = self.git("mktree", content=b"")
        self.objects = self.path / ".git" / "objects"

    def run(self, *args, content=None, codes=(0,)):
        run = subprocess.run(args, cwd=self.path, env=self.env, capture_output=True,
                             input=content, timeout=12)
        if run.returncode not in codes:
            raise AssertionError((args, run.returncode, run.stdout[:300], run.stderr[:300]))
        return run

    def git(self, *args, content=None):
        return self.run("git", *args, content=content).stdout.decode().strip()

    def create(self, parents, state, message):
        args = ["commit-tree", self.tree]
        for parent in parents:
            args.extend(["-p", parent])
        if state != "unsigned":
            args.append("-S" + str(self.other if state == "unlisted" else self.key))
        oid = self.git(*args, "-m", message)
        if state == "invalid":
            oid = self.write(self.body(oid) + b"changed\n")
        return oid

    def body(self, oid):
        return self.run("git", "cat-file", "commit", oid).stdout

    def write(self, body, kind="commit"):
        return self.git("hash-object", "-t", kind, "-w", "--literally", "--stdin", content=body)

    def loose(self, oid):
        return self.objects / oid[:2] / oid[2:]

    def check(self, base, tip, *options, codes=(0, 1)):
        run = self.run(TOOL, f"{base}..{tip}", "--signers", self.policy, "--json", *options, codes=codes)
        report = json.loads(run.stdout)
        assert report["approved"] == (run.returncode == 0)
        assert report["complete"] == (run.returncode != 2)
        return report


def compare(repo, rng, number, counts):
    states = {}
    nodes = []
    for i in range(rng.randint(4, 11)):
        limit = min(i, rng.choice((1, 1, 2, 3, 5)))
        degree = rng.randint(int(i > 0 and rng.random() < .9), limit)
        parents = rng.sample(nodes, degree)
        state = rng.choice(tuple(STATES)) if number % 7 else "allowed"
        oid = repo.create(parents, state, f"graph {number} vertex {i}")
        states[oid] = state
        nodes.append(oid)
        if degree > 1:
            counts["merges generated"] += 1

    base = rng.choice(nodes) if number % 3 else nodes[0]
    tip = rng.choice(nodes) if number % 4 else nodes[-1]
    interval = f"{base}..{tip}"
    ancestor = repo.run("git", "merge-base", "--is-ancestor", base, tip, codes=(0, 1)).returncode == 0
    expected = repo.git("rev-list", interval).splitlines()
    log = repo.git("log", "--format=%H %G?", interval).splitlines()
    statuses = dict(line.split() for line in log)
    assert statuses == {oid: STATES[states[oid]] for oid in expected}, (number, statuses, states)
    waive = rng.choice((True, False))
    report = repo.check(base, tip, *(["--allow-non-ancestor"] if waive else []))
    gate = repo.run(TOOL.with_name("gitrange-static"), interval, repo.path, repo.policy, codes=(0, 1))
    lines = gate.stdout.decode().splitlines()
    decision = lines.pop().split()[0]
    strict = ancestor and all(v == "G" for v in statuses.values())
    assert gate.returncode == int(not strict) and decision == ("APPROVE" if strict else "REFUSE")
    assert sorted(line.split()[:2] for line in lines) == sorted([oid, states[oid]] for oid in expected)
    actual = report["commits"]
    assert sorted(row["oid"] for row in actual) == sorted(expected), (number, report, expected)
    assert report["ancestor"] == ancestor
    assert report["approved"] == ((ancestor or waive) and all(v == "G" for v in statuses.values()))
    for row in actual:
        state = states[row["oid"]]
        assert row["status"] == state, (number, row, state)
        counts[state] += 1
    counts["approved" if report["approved"] else "refused"] += 1
    counts["ancestor" if ancestor else "divergent"] += 1
    counts["equal pins"] += base == tip


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--each", type=int, default=1250)
    parser.add_argument("--format", choices=["sha1", "sha256"])
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("requires assertions")
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as name:
        for seed, algorithm in enumerate(("sha1", "sha256"), 2612):
            if args.format and algorithm != args.format:
                continue
            repo = Fixture(Path(name), algorithm)
            rng = random.Random(seed)
            counts = Counter()
            for number in range(args.each):
                if number % 100 == 0:
                    assert shutil.disk_usage(name).free > 5_000_000_000
                    print(algorithm, number, flush=True)
                compare(repo, rng, number, counts)
            print(algorithm, args.each, dict(counts), flush=True)


if __name__ == "__main__":
    main()
