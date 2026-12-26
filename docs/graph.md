# The graph behind the report

Assign one position to each full commit ID in the union of both histories.
For every parent edge from c to p put c in children[p]. Require c < p.
Such a numbering exists for a finite acyclic graph. The adapter visits
the parent closure. Worker IO checks the order, builds the child lists
and compares each ordered parent list to the parsed headers.

A path starts at the given root and extends by one child-to-parent edge
at a time. To mark everything reachable from r, scan from zero upward.
At i append true if i equals r or a listed child is already marked.
The prefix invariant says that every old bit is true exactly when
a path ends there. The new bit has a witness in either case. Conversely,
a path to i either starts there or has a last edge from a smaller
position. That position already has its correct bit. Old bits do not
change. No bound on path length or number of parents enters the argument.

Run the scan for both pins. Inspect each position once in ascending
order. Emit its index when the tip bit is set and the base bit is clear.
The evidence table is indexed by the same position. For a fixed position
the count in the report must be one if it meets that test and zero
otherwise. This excludes a duplicated row even in a diamond.

The ancestry bit is the tip scan at the base position. A release passes
exactly when ancestry holds or the caller waived it, and every emitted
position has valid, authorized evidence. Missing evidence must fail.
This statement assumes the two requested object IDs have been read
successfully. Any failure before the scan is a separate error outcome.

## Where to look

In specs/Lib.antt, paths relates scan to inductive Reaches. Theorems
exact and unique cover all positions, including unused numbers.
Theorem reported adds the valid and listed bits for the same index.
Theorem decision includes both endpoint bounds and both implications
of the release rule. The total Rattle functions review and annotate
return the corresponding computed values. Loop invariants are in
proofs/Invariants.antt.

## Bytes behind a row

In objects/specs/Lib.antt, frame includes type, decimal byte count,
NUL and the entire object. oid applies the Git object format hash.
parse folds LF-terminated lines and a possibly unterminated tail.
It returns the grammar result, ordered links, signed payload and
unfolded armor. A commit signature consumes exactly its header and
the continuation lines that immediately follow. A tag signature
begins at a recognized armor line in the message. No character set
conversion takes place. The parser rejects NUL, CR in headers,
misplaced links and repeated or wrong-format commit signatures.

policy produces ordered pairs of labels and encoded keys. Blank lines
and comments contribute no entry. Malformed entries cannot match a
canonical public key. Worker IO requires every record to match the
corresponding proposed label and re-encoded Ed25519 key. It also
rejects duplicates. Python separately checks the input subset.

In worker/specs/Lib.antt, bound requires a successful parse, matching
object ID and an SSHSIG envelope equal to the armor after dropping LF.
signed_object returns this bit, the links, the armor, the verification
bit and two membership results. Its valid contract is Signed over
the parsed payload. The two membership contracts check the decoded
list and the encoded key in the parsed policy. Worker IO rejects a
false binding, different links or armor, or disagreement on membership
before reporting a signature. The proof covers these pure functions.
The IO between them is tested. See [trust](trust.md) for the boundary.
