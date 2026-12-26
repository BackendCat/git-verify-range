# Eight libraries in one program

Use this root when changing the dependencies of the range checker.
Keep the checkouts beside git-verify-range. Set up Rattle in
`git-verify-range/.cache/upstream` as in [Contributing](../../CONTRIBUTING.md).

From this directory in the source checkout run `bazel test //:together --nocache_test_results --test_output=all`.
The root selects one checkout of each dependency. Overrides in other
modules do not select versions here.

Select passhash 0.3.0 and Ratchet 0.4.1 at the root to use Vintage 0.3.1,
Treelog 0.1.1, Attested 0.1.1, git-verify-range 0.1.1, Rejoin 0.5.0
and KDBX 0.4.0 (fd68bdc) in one program. Older copies of SHA-512 or ChaCha20
can have the same crate name as a target from passhash.

The test checks the Ed25519 signature from Treelog's recorded Go log head.
It passes the result of an inclusion check to the public range
function as sample evidence. Inclusion alone says nothing about who
signed a commit. The SSH check is private to the program. Run the
[program tests](../../CONTRIBUTING.md) for that part. The test also
checks a Vintage round trip and two refusals on invalid input. It
does not open a real vault or verify a release.
