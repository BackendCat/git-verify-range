# What a release job must trust

* Install the program and its Rattle worker outside the supplied tree.
  Run with a trusted OS, Git, filesystem and temporary directory.
  Give the reader a stable local snapshot. Do not let writers race the
  scan. Treat Git's pack decoder as code that must safely handle input.
* Retain the approved base ID and choose the candidate ID independently.
  A literal tag ID binds an annotated tag. Record its ID as well as the
  peeled commit. A lightweight tag has the ID of its target. A name alone
  cannot detect movement. Use the reported commit for the build. A later
  checkout by name can select different code.
* Supply a static SSH allowed signers file from outside the update.
  Each listed key may sign every commit, including merges. The principal
  labels the key. No comparison with a self-asserted email. Decide key
  retirement and revocation before making this snapshot. A timestamp in
  the commit provides no independent clock.
* In the extended CLI the Python reader proposes links, policy entries and decoded SSH
  fields. The Rattle worker checks them against raw policy, commit
  and tag bytes. It constructs the SSH message from the parsed bytes.
  Verification relies on ratchet's strict Ed25519 contract, the hash
  implementations, their specifications and the toolchain. See
  [the graph and byte contracts](graph.md). A tag cannot substitute
  for a commit signature.
* In that CLI trust Python to pass the selected policy and objects, resolve and
  peel endpoint pins, enforce reader limits and keep the ID table
  unique. Trust the worker pipe code to construct the graph from
  checked links and enforce the results of the pure functions.
  These are separate proofs with IO between them. The combined
  optional rule and its reporting run in Python.
* Trust the bridge to bind each signature result to its slot and to
  render the response faithfully. The graph question covers commit and
  endpoint tag objects. The reader also rehashes the local trees and
  blobs. Git supplies an empty tree even without a backing file. Check
  its loose encoding or packed inventory too. This is no pack audit.
  Gitlinks identify external commits. Their contents, Git LFS targets,
  fetched dependencies and generated binaries are outside this check.
  An equal pair of pins still requires complete history. A failed run,
  a killed process and truncated output give no approval.

## Static entry point

Trust the Bash script, GNU utilities and Git to isolate the input
store and supply the requested pins and policy file. rev-list suggests
an order. The executable reads cat-file output, checks each hash,
derives links from parsed bytes and requires every parent and content
reference locally. It checks tag targets, topological order, policy
key encodings and the SSH witness against the proved functions. Trust
the stream framing, table assembly, content checks and reporting in
worker/src/batch.rt. These have no end-to-end functional theorem.
Gitlinks remain external.

A terminator after the objects and a completion record after the replay
stream are mandatory. The script withholds stdout until Git, the pipe
producer and the judge have exited successfully or returned a complete
refusal. The script is responsible for replay status and base counts.
The judge binds each match to a commit, both parents in order and the
recorded tree. This path attempts replay for every new merge when
enabled. A signed merge can pass even if its replay differs.

This path accepts up to 64 MiB per content object, 8 MiB per commit
or tag, 512 MiB of history and 4 GiB of content. It buffers an object
and retains the commit bodies. Reader limits below describe the
extended entry point. Bound CPU, memory, disk and time externally.

## Object identity

Git supplies object bytes via isolated `cat-file --batch`. Both Python
and Rattle rehash commits and tags. A signed parent edge or a saved
ID can still refer to different contents under a collision. Prefer
SHA-256 at the source. An extra digest computed after import cannot
reconstruct which object a signer saw.

`git version --build-options` can report SHA1_DC. That build uses
[collision detection](https://github.blog/news-insights/company-news/sha-1-collision-detection-on-github-com/)
when hashing with the protected implementation. Reading stored bytes
does not certify a scan. The Rattle SHA-1 function implements FIPS
180-4 without collision detection. No collision resistance theorem
is claimed.

## Git replay

`--allow-clean-merges` asks the installed Git to compute a tree.
Use a trusted, pinned Git. Tested on 2.56.1. Modern
[merge-tree](https://git-scm.com/docs/git-merge-tree/2.38.0)
supports writing a tree since 2.38. This invocation also needs
[attribute source and no lazy fetch](https://git-scm.com/docs/git/2.45.0)
and [strategy options](https://git-scm.com/docs/git-merge-tree/2.49.0).
A missing flag, warning or execution error makes the check incomplete.
Record the reported version. Different Git versions can disagree.

* Require two distinct parents in recorded order. Check
  `merge-base --all` for one base. Reject unrelated histories and
  multiple best bases, including criss-cross histories where Git
  could construct a virtual base. Never choose an arbitrary base.
* Use `merge-tree --write-tree` once per pair. Require exit zero,
  no conflicts and the recorded tree ID. Exit one refuses even if
  the ID matches or the conflict path list is empty. Do not use
  batch exit status to infer individual results. Compare trees
  recursively, without rename grouping or text conversion, to
  report differing paths. JSON preserves odd bytes via surrogate
  escapes. Text escapes untrusted path names.
* Run without repository configuration, hooks, grafts, replacements,
  external drivers or a checkout. Use a temporary object directory
  and the isolated input view. Read [attributes](https://git-scm.com/docs/gitattributes)
  from an empty tree with no system or user attributes. A tracked
  union driver could otherwise silently combine conflicting edits.
  Enable rename detection at 50 percent with no candidate limit.
  Treat directory rename ambiguity as a conflict. Disable
  renormalization. A costly rename search can time out.

## External OpenPGP

Trust the independent binary public key export, primary pins, system
clock and /usr/bin/gpg. Refresh the export to include revocations.
Use a fresh home, no options file, no agent startup, no automatic
key retrieval and no user keyring. Pass a detached signature and
the exact checked payload on stdin. Require exit zero and a single
NEWSIG, GOODSIG, VALIDSIG sequence from the status descriptor.
Reject unknown status records, expired or revoked keys, text
signatures and multiple signatures. Require v4, SHA-256, SHA-384
or SHA-512 and a pinned 40-digit primary fingerprint. GnuPG checks
the signing subkey. Ignore user IDs and trust labels for authorization.

Two known GitHub web primary keys are excluded in reader/openpgp.py.
Do not authorize other hosting keys. The exclusion cannot anticipate
rotations. A missing key or failed verification cannot satisfy this
rule. This check applies to commits. It has no Rattle proof. A merge
that fails it may still qualify for separately enabled tree replay.

## Reader limits

* One object format. Normal Git commit headers, a single matching
  signature header and at most 64 tag layers. Direct loose or packed
  tags for the optional name check. No alternates, linked worktree
  indirection, reftable name resolution or lazy fetching.
* 1 MiB per SSH policy or header, 16 MiB OpenPGP export, 64 KiB SSH armor, 16 MiB packed refs,
  4096 packs. At most 250000 commits and tags, 1000000 parent edges,
  8 MiB per commit, tag or tree, 512 MiB total commit and tag data.
* 1000000 trees and blobs, 4000000 tree entries, 4 GiB total contents.
  Files stay unmaterialized. No symlink target is followed from a tree.
  The evaluation alarm is 300 seconds. The worker gets at most 240.
  Missing inputs or limit failures cannot authorize an update.
