# May we take this Git update?

Build for a buyer who already holds two object IDs and an independent
SSH release list. On Monday the vendor can hand over a signed merge
from a permitted key. One side has an unsigned commit. Refuse it and
name that commit even when the vendor approves the merge.

[Guix](https://guix.gnu.org/manual/en/guix.pdf#page=104) works outside
Guix. It checks OpenPGP signatures against parent authorizations, with
a [fallback list for older history](https://arxiv.org/abs/2206.14606).
Use it for that delegation model. [Sequoia](https://sequoia-pgp.gitlab.io/sequoia-git/user-manual/introduction.html)
can use an external OpenPGP policy. One authenticated path suffices.
Neither rule supplies this downstream SSH decision on every branch.

[Git log](https://git-scm.com/docs/git-log) shows %G?, %GF and %GS.
In a trusted clone a script can combine those with ancestry and pins.
[gittuf](https://github.com/gittuf/gittuf) adds ref history and policy
for participants. [gitsign](https://github.com/sigstore/gitsign/blob/main/docs/cli/gitsign_verify.md)
checks certificate claims. [GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)
checks pushes. [Repasar](https://github.com/rogeruiz/repasar) checks PRs.
[RattleVCS](https://github.com/Dizory/RattleVCS) handles objects and
[rattle-ssh](https://github.com/PraxisGrove/rattle-ssh) handles SSH.

## Boundary

Run trusted code outside the checkout. Supply full SHA-1 or SHA-256 IDs.
A tag object pins the tag and its target. A mutable name cannot reveal
its own past. Compare it with a retained ID before use. Build the exact
reported commit. Trust Git for pack decoding via isolated cat-file
--batch. Ignore local config, hooks, refs, grafts, mailmap and shallow
metadata. Never fetch. Rehash type, length, NUL and bytes. A collision
could bind different contents to a trusted ID. Prefer SHA-256.

Read every parent to roots on both sides. Validate type, closure and
acyclic order. Mark reachability twice. Emit each tip-minus-base ID once
with signature evidence. Require ancestry unless explicitly waived.
No missing commit or tag, parse failure or exhausted budget can pass.
Check local trees and blobs too. Build provenance is a separate question.

Check the Git SSHSIG payload locally with namespace git and strict
Ed25519. Use ratchet for the Rattle verifier. Treat byte decoding,
object hashes, policy snapshot, ID indexing and transport as inputs
to the graph proof. Keep the key fingerprint separate from principal
and author. Every merge follows the same rule. Refuse other schemes
including GitHub web OpenPGP signatures. A hosting key cannot establish
which individual approved a release.
