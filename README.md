# git-verify-range

The [GitHub Action](#in-github-actions) now stops with status 2 for a commit over 64 MiB or a tree over 256 MiB.

Is every Git commit you deploy signed, or just the latest one?
`git-verify-range` checks each new commit against your list of SSH Ed25519 keys.

In a proved [Rattle](https://github.com/anthropics/rattle) build, the checker can approve a commit table only if the tip descends from the base and every new commit qualifies.
Tests cover the Git input, the script and the exception for clean merges. That exception is off by default.
A signature cannot tell you which branch the signer intended. Start from a commit you trust and keep your signer list outside the repository being checked.

[![proved build](https://github.com/BackendCat/git-verify-range/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/git-verify-range/actions/workflows/proved.yml)
[![Linux and macOS](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

## Example

Ann signed the tip. The unsigned `Update dependencies` blocks the build.
Run [Install](#install) first. Stay in the extracted folder.

```sh
base=$(git -C app rev-parse HEAD~2)
tip=$(git -C app rev-parse HEAD)
./git-verify-range "$base..$tip" --repo app --signers examples/signers
```

<!-- output of the next script -->
```text
ok      b658eeda725465f10b1c3ea10c23adee4ca02fa7  ann@example.org  "Round the tax per line"
REFUSED 0244da4ce05200827ef415c18a74ae7ff687a4ca  not signed  "Update dependencies"
REFUSED: 1 of 2 new commits. Don't build b658eeda725465f10b1c3ea10c23adee4ca02fa7
```

`git merge --verify-signatures` checks only the tip. It accepts this one if you list Ann's key in `gpg.ssh.allowedSignersFile`.

Check full commit IDs from the fetch before checkout. Put both [files](#install) on PATH.
`--allow-clean-merges` accepts an unsigned merge only if Git reproduces its tree without conflict from two distinct parents with exactly one merge base.
New commits on both sides must pass. This can admit an old signed branch. Omit the option to require signed merges.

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

## Do you need it, if GitHub requires signed commits?

GitHub accepts signatures by an account key or GitHub itself. This program checks your list of keys.

| What happens | GitHub's rule | This program |
|---|---|---|
| A stolen token pushes an unsigned commit | stops it | stops it |
| Somebody in a stolen account adds a key, or edits a file on the web page, where GitHub signs | takes it | stops it |
| A stolen admin account switches the rule off | takes it | stops it |
| A force push replaces the history | needs the rule "Block force pushes" | stops it |
| A merge signed by GitHub | checks incoming commits too | needs `--allow-clean-merges` and the replay conditions above |
| A squash, rebase or bot update | unsigned commits can block even a squash GitHub would sign | stops commits without a listed signature |
| The laptop with the key is stolen | takes it | takes it |

A workflow on the branch being checked can change in the same push. Keep the decision on a separate server or in a separately controlled deployment repository.
You can sign a local squash. OpenPGP, RSA and security keys don't count.

## In GitHub Actions

Run this in a separate, trusted deployment repository. Commit your [signer list](#the-list) there as `signers`.
Set repository variables `APP_REPOSITORY` to the public application's `owner/name` and `DEPLOYED_SHA` to the full ID you trust already.

```yaml
name: git-verify-range
on: workflow_dispatch
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - id: candidate
        env:
          APP: ${{ vars.APP_REPOSITORY }}
        run: |
          git clone --bare "https://github.com/$APP.git" app.git
          tip=$(git -C app.git rev-parse HEAD)
          echo "tip=$tip" >> "$GITHUB_OUTPUT"
      - uses: BackendCat/git-verify-range@456d40870699afcffc489596102208658f683307
        with:
          repository: app.git
          range: ${{ vars.DEPLOYED_SHA }}..${{ steps.candidate.outputs.tip }}
          signers: signers
```

The Action runs git-verify-range 0.2.2. It reads large files in 64 KiB blocks.
If your workflow still uses 0.1.0, update the revision after `@`. That version holds whole files in memory and can exhaust the runner.
Both versions stop at files over 2,000,000,000 bytes.

The bare clone gets the history without checking out the application.
Every new commit needs a listed signature. Read refusals in the job summary.
After status 0, deploy exactly `${{ steps.candidate.outputs.tip }}`. Update `DEPLOYED_SHA` only after deployment.

## Install

The proved build is for x86-64 Linux with AVX2.
[Mac, ARM Linux and older PCs](docs/portable.md) have optional `-unproved` downloads.
Unproved means this build lacks Rattle's compiler proof.
Sign in to GitHub CLI before verifying either archive.
For `-unproved`, set `file` as in [Download and check](docs/portable.md#download-and-check) and run
`gh attestation verify "$file" --repo BackendCat/git-verify-range --source-ref refs/tags/v0.2.2 --signer-workflow BackendCat/git-verify-range/.github/workflows/unproved.yml`.

### Proved build

You need x86-64 Linux with AVX2 (`grep -c avx2 /proc/cpuinfo` prints more than 0), Bash, GNU coreutils, and Git 2.38 or later.

These lines fetch the program and a small history with the two commits from above. The last one gives the same answer:

<!-- script -->
```sh
curl -fLO "https://github.com/BackendCat/git-verify-range/releases/download/v0.2.2/git-verify-range-0.2.2-linux-x86_64.tar.gz{,.sha256}" &&
  sha256sum -c git-verify-range-0.2.2-linux-x86_64.tar.gz.sha256 &&
  tar -xf git-verify-range-0.2.2-linux-x86_64.tar.gz &&
  cd git-verify-range-0.2.2-linux-x86_64 &&
  git clone -q examples/history.bundle app &&
  base=$(git -C app rev-parse HEAD~2) &&
  tip=$(git -C app rev-parse HEAD) &&
  ./git-verify-range "$base..$tip" --repo app --signers examples/signers
```
<!-- status 1 -->

`sudo install git-verify-range git-verify-range-checker /usr/local/bin/` puts it on your path, and then Git knows it as `git verify-range`. The two files belong together: a script that runs Git and a checker that verifies the commits.

Verify the build in the original folder with `gh attestation verify git-verify-range-0.2.2-linux-x86_64.tar.gz --repo BackendCat/git-verify-range`.

## The list

Use this `allowed_signers` subset, one line per person. Expiry options give status 2.

```text
ann@example.org namespaces="git" ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEFk...
```

To draft a list from recent commits, run this in your project after installation.
Choose an earlier commit in place of `HEAD~50` if you have fewer than 50 first-parent steps.
If `signers.proposed` already exists, choose another output name to keep your changes.

```sh
git verify-range "$(git rev-parse HEAD~50)..$(git rev-parse HEAD)" --propose > signers.proposed
```

Status 0 here only means the draft is ready. Nothing is approved.
Each key shows a fingerprint and up to three common committer names and addresses. Non-ASCII characters are removed.
A thief's key can appear too. **Confirm each fingerprint by phone or chat.** Remove the `#` from trusted keys. Save the list as `signers`.

Before enforcing the list, try this on the branch **after** a rebase or squash.
Standard error counts unsigned commits, OpenPGP headers and other unusable signatures outside the proposal.
An OpenPGP header proves nothing here. GitHub may sign a web merge itself.
A squash replaces the original commits, and a rebase may leave new ones unsigned.
Check the final IDs. Review a bot's changes before you sign them.

Keep the list and the script on the server, where a push can't change them. If somebody leaves, remove the line. Removing a key has no effect on commits already in BASE.
On rotation, confirm the new fingerprint independently. Remove the old key to refuse it on every new commit.
Dates in commits cannot establish when a key was revoked. There is no lookup of revoked keys.

For a squash or `git cherry-pick -S ID`, configure Git to sign with a listed SSH Ed25519 key. Replace `ID` with the bot commit you reviewed.

## Calls

`git verify-range BASE..TIP --signers FILE [--repo FOLDER] [--allow-clean-merges]`. BASE is what you trust already, TIP is what you want to build. Both are
full IDs, since a name can point elsewhere a moment later.

| Status | |
|---|---|
| 0 | With `--signers`, every new commit passed. Build TIP by ID. `--propose` writes a draft with no keys if BASE equals TIP. |
| 1 | Refused. Each commit that is the reason is marked. |
| 2 | The check or the write failed. Check standard error for a wrong call, a shallow clone, replaced or missing objects, or a full disk. |
| 3 | With `--signers`, BASE and TIP are the same commit. |

## Compared to

- **`git log --format=%G?`** needs a verifier and trust settings for the signature type. Scripts that read its output can miss empty ranges,
  force pushes or Git errors. This program can also replay clean merges.
- Bitcoin Core's **[verify-commits](https://github.com/bitcoin/bitcoin/tree/master/contrib/verify-commits)** checks OpenPGP signatures along the first-parent chain. It checks merges separately.
- **[sequoia-git](https://gitlab.com/sequoia-pgp/sequoia-git)** and **[guix git authenticate](https://guix.gnu.org/manual/en/html_node/Invoking-guix-git-authenticate.html)**
  use OpenPGP and keep the list in the repository, where signed commits change it. That is better for a project with many users.
- A **[gittuf](https://github.com/gittuf/gittuf)** user can record branch updates pushed by others.

## Guarantees

The program is written in [Rattle](https://github.com/anthropics/rattle), a language like Rust with a proof checker. A build with proofs checks that an approval
means: TIP comes after BASE, and each commit that TIP has and BASE has not is one that counts, TIP included. It also checks what a
good signature is, down to the bytes of the commit. Reading Git's output, clean merges and the script are tested, not proved. [Each promise and what holds it](docs/guarantees.md).

## Limits

- On one Linux builder, 50,000 signed commits with an empty tree took 7.6 seconds and 72 MiB. A single new 256 MB file in a small test history took under 7 MiB in both object formats.
- The 0.2.2 CLI stops with status 2 for a commit over 64 MiB, a tree over 256 MiB or a file over 2 GB (2,000,000,000 bytes).
- Only SSH keys of the kind `ssh-ed25519`. Others are refused by name.
- **A signature doesn't say what a commit was meant for.** Somebody in a stolen account can take a forgotten branch of yours into `main`, if you
  signed it. With `--allow-clean-merges` the button is enough for that.
- The check assumes BASE and its history are trusted.
- The author in a commit isn't compared with the name in the list.
- Submodules and files in Git LFS aren't checked.
- It reads the whole history each time: 83,000 commits (git/git) take 1.3 seconds and 210 MB on a laptop.

## The Rattle library

In a Rattle project, add `"@git_verify_range//:git_verify_range"` to the target's `deps`.
Only the command needs passhash and ratchet. Add these lines to your root `MODULE.bazel`.

```python
bazel_dep(name = "git_verify_range")
git_override(module_name = "git_verify_range", remote = "https://github.com/BackendCat/git-verify-range.git", tag = "v0.2.2")
```

## Documentation

- [What it promises, and what it doesn't](docs/guarantees.md)
- [How to build, prove and test](CONTRIBUTING.md)
- [Changes](CHANGELOG.md)

Did it find something, or miss something? [Tell us](https://github.com/BackendCat/git-verify-range/issues)

## License

MIT, see [LICENSE](LICENSE). The licences of others in the program are in the archive of each release.

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
