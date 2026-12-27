# Changelog

## 0.2.3 - 2026-12-27

The command builds with passhash 1.0.0. The guide explains which commits and files a range check covers.

## 0.2.2 - 2026-12-26

- A Rattle project can now depend on `git_verify_range` without adding
  passhash and ratchet to its root module. Only the command needs those sources.
  The library interface and command behaviour are unchanged.

## 0.2.1 - 2026-12-26

- Add optional unproved archives for Apple silicon, Intel Macs, ARM64 Linux
  and older x86-64 Linux processors. See [installation](docs/portable.md).
- The proved x86-64 Linux archive ships independently.

A commit of more than 64 MiB and a folder whose list is longer than 256 MiB give status 2.

## 0.2.0 - 2026-12-26

Try `--propose` before requiring SSH signatures. Standard error now separates
unsigned commits from unchecked OpenPGP headers and other unusable signatures.
The proposed file and acceptance rules are unchanged.
Large blobs are hashed in 64 KiB reads for SHA-1 and SHA-256 repositories.
The README includes a deployment Action pinned to the 0.1.0 checker.

## 0.1.1 - 2026-12-26

The archive includes the README, its documents, a Git bundle and a list of signers. The example has an unsigned commit below a signed one.

The SSH checker and Ed25519 now use the same SHA-512. The rules for accepting a range stay the same.
Use passhash 0.3.0 and Ratchet 0.4.1 in the root module.

## 0.1.0 - 2026-12-26

The first version. [docs/guarantees.md](docs/guarantees.md) lists what it promises, and what holds each promise.

- `git verify-range BASE..TIP --signers FILE` tells whether every new commit was signed with an SSH key of the kind Ed25519 that the file names.
- `--allow-clean-merges` also takes a merge that Git makes again with the same files, such as those of GitHub's button.
- `--propose` writes such a file from the keys in a range, for a person to check.
- The status is 0 for yes, 1 for refused, 2 if it could not be checked, and 3 if there was nothing to check.
