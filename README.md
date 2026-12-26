# git-verify-range

Checks on your own server, before it builds or deploys, that somebody on your list signed every new commit.<br>
Whoever steals a GitHub account can push with it, but can't sign with the SSH key on your laptop.

[![proved build](https://github.com/BackendCat/git-verify-range/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/git-verify-range/actions/workflows/proved.yml)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

## Example

A server that updates itself from GitHub every few minutes, with the check in between:

<!-- server -->
```bash
#!/bin/bash
set -euo pipefail
cd /srv/app
git fetch --quiet origin main
running=$(git rev-parse HEAD)
wanted=$(git rev-parse FETCH_HEAD)
[ "$running" != "$wanted" ] || exit 0
git verify-range "$running..$wanted" --signers /etc/app/signers --allow-clean-merges
git checkout --quiet --detach "$wanted"     # only after status 0
```

Somebody pushed from Ann's account. Ann worked on, and signed the next commit. The server stays where it is:

<!-- output of the next script -->
```text
ok      b658eeda725465f10b1c3ea10c23adee4ca02fa7  ann@example.org  "Round the tax per line"
REFUSED 0244da4ce05200827ef415c18a74ae7ff687a4ca  not signed  "Update dependencies"
REFUSED: 1 of 2 new commits. Don't build b658eeda725465f10b1c3ea10c23adee4ca02fa7
```

**Git's own option would have taken it.** `git merge --verify-signatures` looks at the last commit only, and that one is signed.

## Do you need it, if GitHub requires signed commits?

GitHub asks for a signature by any key of the account, or by GitHub itself. This program asks for one by a key that you wrote down.

| What happens | GitHub's rule | This program |
|---|---|---|
| A stolen token pushes an unsigned commit | stops it | stops it |
| Somebody in a stolen account adds a key, or edits a file on the web page, where GitHub signs | takes it | stops it |
| A stolen admin account switches the rule off | takes it | stops it |
| A force push replaces the history | needs the rule "Block force pushes" | stops it |
| The button "Create a merge commit" | takes it | with `--allow-clean-merges`: takes it if Git makes the same files again |
| The buttons "Squash" and "Rebase", and bots such as Dependabot | takes what GitHub signs | **stops it, each time** |
| The laptop with the key is stolen | takes it | takes it |

**You don't need it** if nothing of yours builds outside GitHub: whoever can push can also change the workflow that checks.
It doesn't fit if your team squashes, or signs with OpenPGP keys, RSA keys or security keys.

## Install

You need x86-64 Linux with AVX2 (`grep -c avx2 /proc/cpuinfo` prints more than 0), Bash, GNU coreutils, and Git 2.38 or later.

These lines fetch the program and a small history with the two commits from above. The last one gives the same answer:

<!-- script -->
```sh
curl -fLO "https://github.com/BackendCat/git-verify-range/releases/download/v0.1.1/git-verify-range-0.1.1-linux-x86_64.tar.gz{,.sha256}" &&
  sha256sum -c git-verify-range-0.1.1-linux-x86_64.tar.gz.sha256 &&
  tar -xf git-verify-range-0.1.1-linux-x86_64.tar.gz &&
  cd git-verify-range-0.1.1-linux-x86_64 &&
  git clone -q examples/history.bundle app &&
  ./git-verify-range 0aa0651a85e36126af599b07b65c1088872ad2db..b658eeda725465f10b1c3ea10c23adee4ca02fa7 \
    --repo app --signers examples/signers
```
<!-- status 1 -->

`sudo install git-verify-range git-verify-range-checker /usr/local/bin/` puts it on your path, and then Git knows it as `git verify-range`. The two files belong together: a script that runs Git, and the program that judges.

Whether GitHub built the archive from this repository: `gh attestation verify git-verify-range-0.1.1-linux-x86_64.tar.gz --repo BackendCat/git-verify-range`, in the folder where you began.

## The list

One line for each person, in the form of Git's `allowed_signers`:

```text
ann@example.org namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEFk...
```

Let the history propose it:

```sh
git verify-range "$(git rev-parse HEAD~50)..$(git rev-parse HEAD)" --propose > signers
```

It writes each key with its fingerprint and the names in its commits, behind a `#`. **Ask each person for the fingerprint by phone or chat**, and then
remove the `#`. A thief's key would stand there too.

Keep the list and the script on the server, where a push can't change them. If somebody leaves, remove the line. What already runs stays.

Take over a commit by Dependabot with your own signature: `git cherry-pick -S ID`.

## Calls

`git verify-range BASE..TIP --signers FILE [--repo FOLDER] [--allow-clean-merges]`. BASE is what you trust already, TIP is what you want to build. Both are
full IDs, since a name can point elsewhere a moment later.

| Status | |
|---|---|
| 0 | Every new commit counts. Build TIP by its ID. |
| 1 | Refused. Each commit that is the reason is marked. |
| 2 | It could not be checked: a wrong call, a shallow or partial clone, replaced or missing objects. Standard error says what to do. |
| 3 | BASE and TIP are the same commit, so there was nothing to check. |

## Compared to

- **A line with `git log --format=%G?`** knows every kind of key and needs no installation. Many such lines give 0 for an empty range, after a force
  push, or if Git fails. If yours doesn't, you gain mostly the merges.
- **[verify-commits](https://github.com/bitcoin/bitcoin/tree/master/contrib/verify-commits)** of Bitcoin Core does the same for OpenPGP keys.
- **[sequoia-git](https://gitlab.com/sequoia-pgp/sequoia-git)** and **[guix git authenticate](https://guix.gnu.org/manual/en/html_node/Invoking-guix-git-authenticate.html)**
  use OpenPGP and keep the list in the repository, where signed commits change it. That is better for a project with many users.
- **[gittuf](https://github.com/gittuf/gittuf)** also records which commit was meant for which branch. All who push have to use it.

## Guarantees

The program is written in [Rattle](https://github.com/anthropics/rattle), a language like Rust with a proof checker. A build with proofs checks that an approval
means: TIP comes after BASE, and each commit that TIP has and BASE has not is one that counts, TIP included. It also checks what a
good signature is, down to the bytes of the commit. Reading Git's output, clean merges and the script are tested, not proved. [Each promise and what holds it](docs/guarantees.md).

## Limits

- On one Linux builder, 50,000 signed commits with an empty tree took 7.6 seconds and 72 MiB. A single new 256 MB file in a small test history took under 7 MiB in both object formats.
- Only SSH keys of the kind `ssh-ed25519`. Others are refused by name.
- **A signature doesn't say what a commit was meant for.** Somebody in a stolen account can take a forgotten branch of yours into `main`, if you
  signed it. With `--allow-clean-merges` the button is enough for that.
- What was wrong in BASE before the first check stays.
- The author in a commit isn't compared with the name in the list.
- Submodules and files in Git LFS aren't checked.
- It reads the whole history each time: 83,000 commits (git/git) take 1.3 seconds and 210 MB on a laptop.

## Documentation

- [What it promises, and what it doesn't](docs/guarantees.md)
- [How to build, prove and test](CONTRIBUTING.md)
- [Changes](CHANGELOG.md)

## License

MIT, see [LICENSE](LICENSE). The licences of others in the program are in the archive of each release.
