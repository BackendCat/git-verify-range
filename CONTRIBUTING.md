# Contributing

## Before a change

- **Never status 0 where there was 1, 2 or 3**, unless an issue first says why. For the other direction, look at who is stopped for nothing: they take the
  check out of their script.
- Open an issue first for a change of a promise: a clause in a `src/` folder, a definition in a `specs/` folder, or the meaning of a status.
- Another kind of key needs its verifier with proofs, or it isn't checked at all. There is no second way through another program.

## How it is made

| Folder | |
|---|---|
| `src`, `specs` | Which commits are new, and the rule for an approval. |
| `signature` | Whether one commit has a good signature by a key of the list. |
| `objects` | The form of a commit, of the list and of an SSH signature. |
| `sha1` | SHA-1, for the IDs. |
| `program` | Reads what Git writes, and prints. Tested, not proved. |
| `git-verify-range` | The script that runs Git, away from all settings. |

## Setting up

You need x86-64 Linux with AVX2, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, Python 3.10 or later, and Git and ssh-keygen in `/usr/bin`.
[Rattle](https://github.com/anthropics/rattle) has to be in `.cache/upstream`, at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` and with its
compiler in `rattle/build/rattle`. [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt#on-your-computer) says how to unpack one that is
already built.

## Checks

```sh
bazel build //... && bazel test //...                          # with all proofs
mkdir -p .scratch/try && cp git-verify-range .scratch/try/
cp bazel-bin/program/checker .scratch/try/git-verify-range-checker
export GIT_VERIFY_RANGE=.scratch/try/git-verify-range
python3 -B tests/program.py                                    # calls, verdicts, damaged repositories, failures of Git
python3 -B tests/merges.py                                     # --allow-clean-merges
python3 -B tests/histories.py                                  # the same verdicts as Git on histories by chance
python3 -B tests/readme.py                                     # the script and the output in README.md
tests/refused/run.sh                                           # plants bugs, which the proofs or the tests have to find
```

`tests/real.sh` fetches public repositories and checks known ranges of them. It needs a network and isn't part of each change.

## A release

The version is in `MODULE.bazel`, `program/src/main.rt` and the README. A tag `v*` starts `.github/workflows/release.yml`, which makes the archive and a
draft. `tools/release.sh VERSION` makes the same archive and publishes nothing.

## Rules

- A new function in `src`, `signature`, `objects` or `sha1` gets its `ensures`. No `partial`, no `unproved`, no `axiom`, no hole.
- A new planted bug is a patch in `tests/refused/proofs/` or `tests/refused/tests/`.
- A new promise gets a row in [docs/guarantees.md](docs/guarantees.md). A row gets weaker only with a line in the changelog.
- Messages say what is wrong and what to do.
- Comments say why, not what. Text is plain ASCII, except for AnTT's own symbols.

## Checking the range library with other libraries

Before changing a pin, run [the eight-library test](tests/together/README.md).
It has a separate root so building the checker needs no extra checkouts.
