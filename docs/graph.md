# The graph behind the report

Assign one position to each full commit ID in the union of both histories.
For every parent edge from c to p put c in children[p]. Require c < p.
Such a numbering exists for a finite acyclic graph. The adapter checks
every index and visits the entire parent closure before asking for a verdict.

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

In worker/specs/Lib.antt, Signed relates an Ed25519 signature to
the framed Git message. The worker checks that relation and compares
the whole key with the policy. Its IO routine selects the new rows,
binds the results to positions and writes the response. This binding,
the Python reader and output formatting remain trusted.
