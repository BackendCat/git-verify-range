# gitrange

Check a Git update against a release team's SSH public keys. Run this
from a trusted installation, outside the supplied repository.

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

## Release rule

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

See [trusted inputs and limits](docs/trust.md), [the proof](docs/graph.md)
and [the design](docs/design.md).

## Building

Use the shared Rattle workspace with rattle, ratchet, passhash and this
module mounted as gitrange. Build `@gitrange//worker:judge` with proofs
and test `@gitrange//:vectors`. Copy the resulting Linux x86-64 executable
to `.cache/judge` beside this README. Keep that directory private to the
installation. The worker and reader must come from the same revision.
The CLI needs Python 3.11 or later and Git with --no-lazy-fetch. It uses
/usr/bin/python3 and /usr/bin/git. The project does not ship a binary.

Run tests/cases.py, tests/faults.py and tests/histories.py in a disposable
directory. They use Git and ssh-keygen with synthetic identities. The
public comparison also needs jq, the three bare clones named in
tests/public.sh and an unrelated allowed signers file named release.
