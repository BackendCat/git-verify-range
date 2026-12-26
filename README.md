# gitrange

Check a Git update against a release team's public keys. Run this
from a trusted installation, outside the supplied repository.

## Static SSH check

```sh
./gitrange-static "$approved..$candidate" "$snapshot" "$release_keys"
./gitrange-static "$approved..$candidate" "$snapshot" "$release_keys" --allow-clean-merges
```

One static Rattle executable reads Git's batch stream. A Bash script
isolates Git and waits for both processes. It needs GNU utilities and
Git. It runs without Python. It requires ancestry and reports each
new commit, its SSH status or Git replay, and a verified key blob when
available. Use the exit code and the final summary together.

## Extended check

Use the Python adapter with the same executable for JSON, comparison
with a local tag name, a deliberate ancestry waiver or external GnuPG.

```sh
./gitrange "$approved..$candidate" --repo "$snapshot" --signers "$release_keys"
./gitrange "$approved..$candidate" --repo "$snapshot" --signers "$release_keys" --json
```

Use two full lowercase IDs of the same width, 40 for SHA-1 or 64 for
SHA-256. Retain the approved ID and release policy outside the vendor
tree. The default repository is the current directory. Give a checkout
root with a .git directory or a bare repository. No checkout or fetch
takes place. Supply a stable snapshot, including both complete histories.

To check a release name too, add `--tag v2.0`. The local tag must point
to the exact candidate ID. For an annotated tag this means the tag
object ID. Use an independently retained ID. Learning both from the
same mutable name cannot detect a move. Tag signatures are reported
separately. Build the returned commit ID, even if the name changes.

## Default SSH rule

* Visit every parent, including every side of a merge. Require an
  allowed signature on the merge and on every other new commit.
  A signed tag cannot cover an unsigned commit.
* Require the approved commit to be an ancestor. Equal commits have
  no new rows. With `--allow-non-ancestor`, a rollback can also have
  no new rows. Use this option deliberately.
* Supply a static subset of the Git SSH allowed signers format. For
  example, replace PUBLIC_KEY_BASE64 with the public key blob.

```text
release@example.org namespaces="git" ssh-ed25519 PUBLIC_KEY_BASE64
```

Principals are comma-separated labels. A listed key can sign the entire
range. Author and committer fields grant no authority. The namespace
option may be omitted. Blank lines, comments and public key comments
are accepted. Duplicate keys, certificates, time limits, other options
and other policy key types cause an error. Maintain a separate, current
list of authorized keys. No revocation service or clock is consulted.

Check SSHSIG v1, namespace git, no reserved bytes, SHA-256 or SHA-512,
and strict Ed25519. Refuse other algorithms including RSA, OpenPGP
and X.509. GitHub web signatures use OpenPGP. There is no hosting-key
exception. A hosting badge cannot identify an authorized individual.

## Optional evidence

To accept a merge whose tree Git can reproduce exactly, add
`--allow-clean-merges`. This trusts your Git version. It requires
two distinct parents, one best common ancestor, a conflict-free
merge and equal full tree IDs. The parent order is significant.
The program still checks every new commit on both sides. Review
the reported file names if the trees differ. See the
[replay settings and limits](docs/trust.md#git-replay).

The option gives no assurance about the merge author, message, time
or review of the combined code. Keep the default if you need those
bytes signed. A web squash or rebase makes new commits. The object
cannot reliably distinguish that rewrite from a local edit. Preserve
the original signed commits, or review and sign the new commits
locally. Do the same for Dependabot and Renovate updates. A bot
label or a web service signature grants no authority.

To accept OpenPGP signatures with external GnuPG evidence, supply
a binary public key export and one or more full v4 primary key
fingerprints. Keep both outside the update. For example, with one pin

```sh
./gitrange "$approved..$candidate" --repo "$snapshot" \
  --openpgp-keyring "$public_keys" --openpgp-signer "$primary_fingerprint"
```

Repeat `--openpgp-signer` to authorize another primary. Add
`--signers` to allow SSH keys too. Each authorized key can sign any
commit. [Review the GnuPG contract](docs/trust.md#external-openpgp)
before enabling it.

## Reading a decision

| Exit | Meaning |
|---|---|
| 0 | Complete and approved |
| 1 | Complete and refused by the release rule |
| 2 | Bad arguments, different tag, missing data or incomplete check |

Require success and complete output. A killed process gives no approval.
JSON includes the supplied objects, peeled base and tip, ancestry,
waiver, policy file SHA-256, local object counts, tags and commit rows.
An incomplete evaluation returns an error. Argument errors go to stderr.

Each row gives an ID and signature status. Commit rows include parent IDs.
An allowed signature is valid and its key is listed. Unlisted means valid
under a different key. Unsigned, unsupported and invalid are separate
results. A fingerprint on an unverified row is a claim. Principal labels
are returned for verified, listed keys. Check the policy hash against
the policy snapshot used for the decision.

In JSON, `status`, `valid`, `allowed` and `ssh_approved` describe the
SSH check. A row with `status: unsupported` can carry separate
`gnupg` evidence. A `replay` entry gives the Git result, including
tree IDs when available. Use `accepted` for the combined row decision
and `approved` for the complete range decision. Ancestry still applies.
Record the Git version, OpenPGP pins and keyring digest when used.

See [trusted inputs and limits](docs/trust.md), [the proof](docs/graph.md)
and [the design](docs/design.md).

## Building

Use the shared Rattle workspace with rattle, ratchet, passhash and this
module mounted as gitrange. Build `@gitrange//worker:judge` with proofs
and test `@gitrange//:vectors`, `@gitrange//objects:vectors` and
`@gitrange//legacy:vectors`. Copy the resulting Linux x86-64 executable
to `.cache/judge` beside this README. Keep that directory private to the
installation. The worker and reader must come from the same revision.
Use /usr/bin/git with --no-lazy-fetch. The extended CLI also
needs /usr/bin/python3 version 3.11 or later. The project does not ship a binary.

Run tests/cases.py, tests/stream.py, tests/merges.py, tests/pgp.py,
tests/faults.py and
tests/histories.py in a disposable directory. They use Git, ssh-keygen
and GnuPG with synthetic identities. The
public comparison also needs jq, the three bare clones named in
tests/public.sh and an unrelated allowed signers file named release.
