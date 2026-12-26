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
* Trust SSHSIG decoding, the digest functions and Ed25519 verification.
  Treat an unverified embedded key as a claim. GitHub web signatures use
  OpenPGP and cannot pass this policy. A signed tag never substitutes
  for a commit signature.
* Trust the bridge to bind each signature result to its slot and to
  render the response faithfully. The graph question covers commit and
  endpoint tag objects. It says nothing about missing blobs, submodules,
  fetched dependencies, generated binaries or the safety of signed code.
  An equal pair of pins still requires complete history. A failed run,
  a killed process and truncated output give no approval.
