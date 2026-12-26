#!/usr/bin/env python3
"""Compares the program with Git: which commits are new, which signature counts, and the verdict, on histories by chance.
GIT_VERIFY_RANGE names the script. ROUNDS (default 300) and SEED (default: a new one, which is printed) change the run."""

import collections
import os
import random
import tempfile

from kit import PROGRAM, Repository

# What Git's %G? says about each kind.
KINDS = {"ann": "G", "eve": "U", None: "N", "damaged": "B"}


def one(repo, chance, number, counts):
    kind_of = {}
    commits = []
    for at in range(chance.randint(2, 11)):
        parents = chance.sample(commits, chance.randint(0 if chance.random() < .1 else min(at, 1), min(at, chance.choice((1, 1, 2, 3, 5)))))
        kind = "ann" if chance.random() < chance.choice((.6, 1)) else chance.choice(list(KINDS))
        commit = repo.commit(parents, kind, f"{number} {at}")
        kind_of[commit] = kind
        commits.append(commit)
    base = chance.choice(commits[:3])
    tip = chance.choice(commits[-3:])

    by_git = dict(line.split() for line in repo.git("log", "--format=%H %G?", f"{base}..{tip}").splitlines())
    assert by_git == {commit: KINDS[kind_of[commit]] for commit in by_git}
    follows = repo.run("git", "merge-base", "--is-ancestor", base, tip, status=None).returncode == 0
    expected = 3 if base == tip else 0 if follows and set(by_git.values()) == {"G"} else 1

    ran = repo.run(PROGRAM, f"{base}..{tip}", "--signers", repo.signers, status=expected)
    rows = [line.split()[:2] for line in ran.stdout.decode().splitlines() if line.startswith(("ok ", "REFUSED "))]
    assert sorted(rows) == sorted(["ok" if state == "G" else "REFUSED", commit] for commit, state in by_git.items())
    counts[f"status {expected}"] += 1
    counts["commits"] += len(rows)


def main():
    seed = int(os.environ.get("SEED", random.randrange(10**9)))
    rounds = int(os.environ.get("ROUNDS", 300))
    print("SEED", seed)
    for algorithm in "sha1", "sha256":
        with tempfile.TemporaryDirectory() as folder:
            repo = Repository(folder, algorithm)
            chance = random.Random(seed)
            counts = collections.Counter()
            for number in range(rounds):
                one(repo, chance, number, counts)
        assert min(counts[f"status {status}"] for status in (0, 1, 3)) > 0
        print(algorithm, rounds, "histories, the same as Git:", dict(counts))


if __name__ == "__main__":
    main()
