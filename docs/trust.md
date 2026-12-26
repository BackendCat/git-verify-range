# What a release job must trust

* Install the program and its Rattle worker outside the supplied tree.
  Run with a trusted OS, Python, Git, filesystem and temporary directory.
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
* Trust the reader to frame and hash objects, decode parent IDs and
  signature payloads, and preserve a bijection between full IDs and
  positions. Git supplies packed bytes. An ID comparison assumes distinct
  contents do not share the ID. Under a SHA-1 collision a signed child
  or a saved pin could name two different histories. A second hash made
  after import cannot recover the approver's choice.
* Trust SSHSIG decoding and the selection of payload bytes. Rattle
  checks the construction of the signed message, hashing and key
  membership against the specs. Verification relies on ratchet's
  strict Ed25519 contract and the toolchain.
  Treat an unverified embedded key as a claim. GitHub web signatures use
  OpenPGP and cannot pass this policy. A signed tag never substitutes
  for a commit signature.
* Trust the bridge to bind each signature result to its slot and to
  render the response faithfully. The graph question covers commit and
  endpoint tag objects. The reader also rehashes the local trees and
  blobs. Git supplies an empty tree even without a backing file. Check
  its loose encoding or packed inventory too. This is no pack audit.
  Gitlinks identify external commits. Their contents, Git LFS targets,
  fetched dependencies and generated binaries are outside this check.
  An equal pair of pins still requires complete history. A failed run,
  a killed process and truncated output give no approval.

## Reader limits

* One object format. Normal Git commit headers, a single matching
  signature header and at most 64 tag layers. Direct loose or packed
  tags for the optional name check. No alternates, linked worktree
  indirection, reftable name resolution or lazy fetching.
* 1 MiB per policy or header, 64 KiB SSH armor, 16 MiB packed refs,
  4096 packs. At most 250000 commits and tags, 1000000 parent edges,
  8 MiB per commit, tag or tree, 512 MiB total commit and tag data.
* 1000000 trees and blobs, 4000000 tree entries, 4 GiB total contents.
  Files stay unmaterialized. No symlink target is followed from a tree.
  The evaluation alarm is 300 seconds. The worker gets at most 240.
  Missing inputs or limit failures cannot authorize an update.
