# Install on macOS, ARM Linux or an older PC

Unproved means this build lacks Rattle's compiler proof.
The release checks sample inputs against the proved program.
A release may have only the proved archive.

| System | File |
| --- | --- |
| Linux x86-64 with AVX2 (proved) | `git-verify-range-0.2.1-linux-x86_64.tar.gz` |
| Apple silicon | `git-verify-range-0.2.1-macos-arm64-unproved.tar.gz` |
| Intel Mac | `git-verify-range-0.2.1-macos-x86_64-unproved.tar.gz` |
| Linux ARM64 | `git-verify-range-0.2.1-linux-arm64-unproved.tar.gz` |
| Linux x86-64 without AVX2 | `git-verify-range-0.2.1-linux-x86_64-old-unproved.tar.gz` |

## Download and check

Use Git 2.38 or later and Python 3. Keep the launcher and checker together.
The Mac Command Line Tools provide `/usr/bin/python3`.

Start in an empty folder. Use [GitHub CLI](https://cli.github.com/) for
the attestation. On a Mac, `uname -m` prints `arm64` on Apple silicon
or `x86_64` on Intel or under Rosetta. On Linux set `platform` to
`linux-arm64` or `linux-x86_64-old` instead and use `sha256sum -c`.

```sh
platform=macos-$(uname -m)
name=git-verify-range-0.2.1-$platform-unproved
file=$name.tar.gz
url=https://github.com/BackendCat/git-verify-range/releases/download/v0.2.1
curl -fLO "$url/$file" &&
  curl -fLO "$url/$file.sha256" &&
  shasum -a 256 -c "$file.sha256" &&
  gh attestation verify "$file" --repo BackendCat/git-verify-range \
    --source-ref refs/tags/v0.2.1 \
    --signer-workflow BackendCat/git-verify-range/.github/workflows/unproved.yml &&
  tar -xzf "$file" &&
  cd "$name" &&
  ./git-verify-range --version
```

Look for `OK` and a successful verification. Stop if either check fails.
The version line ends with "Unproved means this build lacks Rattle's compiler proof."

## If macOS blocks the first command

There is no Apple Developer ID signature or notarization. If macOS
cannot verify the developer, check the file and its origin as above.
Only if you trust it, follow [Apple's instructions](https://support.apple.com/en-us/102445)
under System Settings > Privacy & Security > Open Anyway for the named
program. Retry the command. Leave Gatekeeper on. If macOS reports damage
or malware, stop.

## First example

From the extracted folder run

```sh
git clone -q examples/history.bundle app &&
  base=$(git -C app rev-parse HEAD~2) &&
  tip=$(git -C app rev-parse HEAD) &&
  ./git-verify-range "$base..$tip" --repo app --signers examples/signers
```

The signed tip passes. The unsigned "Update dependencies" is refused.
The range exits 1.
