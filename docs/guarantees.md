# What git-verify-range promises

A proof shows that the code does what is written down. This page is what we wrote down, so that you can see what is missing. Most promises say
what is refused, and a program that refuses everything would keep them. So look also at the rows that say what is taken.

"Proof" means that a build with proofs checks this very sentence for the function named. The pieces between these functions are only tested: Git's
output is read, the commits get positions in a table, and each verdict is written to its position. The names of tests are functions in
[tests/program.py](../tests/program.py), if no file is named.

## From a range to exit status

| Step in check mode | How we know |
|---|---|
| Resolve the names and supply the objects and signers. | Git, the system and stable files are trusted |
| Read the stream, assign positions and make the graph. | tested |
| Check a signature against a commit and the supplied list. | proved by `accepted` |
| Put each result in the right row and allow a replayed merge when requested. | tested, with Git trusted for the replay |
| Review the graph and choose a status and heading. | proved by `review` and [conclusion](../specs/Lib.antt) |
| Add IDs, counts and reasons. Write the verdict and pass the status through Bash. | tested, with the system trusted |

The table decision gives 0 and `APPROVED` exactly for approval. Equal
ends give 3 and `NOTHING NEW`. All other completed reviews give 1 and
`REFUSED`. A wrong edge or a yes in the wrong row can still approve a
bad range. Input and output failures can give 2. A successful proposal
or version request says nothing about approval.

## Before you build

| Promise | Held by | Where |
|---|---|---|
| In check mode, status 0 means that TIP comes after BASE, and that each commit that TIP has and BASE has not is one that counts, on every side of every merge. | proof for the table decision, tests for Git input and exit status | `decision` in [specs/Lib.antt](../specs/Lib.antt), `review`; [tests/histories.py](../tests/histories.py) |
| In check mode, status 0 is never about nothing: TIP itself is a new commit, and it counts. | proof for the table decision, tests for the command | `tip-is-new`; `test_same_commit_twice` |
| A commit counts by its signature exactly if its bytes have its ID, the signature in it is a good one by Ed25519 over all its other bytes, made for Git, and the list names that key. | proof, and tests with ssh-keygen and Git | `accepted` in [signature/src/lib.rt](../signature/src/lib.rt); `test_other_hash_and_other_namespace`, `test_damaged_signature` |
| A range that is signed by people on the list is taken, also with SHA-256 IDs, packed, borrowed from another repository or in a worktree. | tests | `test_signed_by_somebody_on_the_list`, `test_sha256_repository`, `test_packed_borrowed_and_worktree` |
| The verdict is the same as what Git says about ancestry and each signature. | tests, on 300 histories by chance in each run | [tests/histories.py](../tests/histories.py) |
| All files of the new commits are there, and their bytes have the IDs that the commits name. | tests | `test_missing_objects`, `test_other_bytes_under_an_id` |
| A shallow or partial clone, grafts and replaced objects give status 2. | tests | `NotChecked` |

## Merges with `--allow-clean-merges`

| Promise | Held by | Where |
|---|---|---|
| A merge without a signature that counts is taken only if Git, with its default settings, makes the same files from the same two parents, without a conflict. | tests | [tests/merges.py](../tests/merges.py) |
| Both sides of such a merge are checked commit by commit. | proof, by the same rule as above, and tests | `decision`; `test_an_unsigned_side` |
| No setting or attribute of the repository changes how the merge is made. | tests | `test_attributes_resolve_no_conflict` |

## The list, and understanding a refusal

| Promise | Held by | Where |
|---|---|---|
| A line that says more than is checked, such as `valid-before`, or that has another kind of key, gives status 2 with its number. It is never skipped. | tests | `test_lines_that_say_more_than_is_checked` |
| `--propose` writes nothing that counts before a person has removed a `#`. | tests | `test_proposal` |
| The proposal lists stay on standard output. Counts of unsigned commits, unchecked OpenPGP headers and other omissions go to standard error. | tests | `test_mixed_proposal` |
| Each refused commit is named with the reason. | tests | `test_one_commit_in_the_middle`, `test_kinds_that_are_not_checked` |
| No text of a commit can control the terminal. | tests | `test_text_of_a_commit_cannot_steer_the_terminal` |

## Together, and over time

| Promise | Held by | Where |
|---|---|---|
| If any call of Git fails, or its output is cut, the status is 2. | tests, which let each call fail in turn | `test_each_call_of_git_that_fails`, `test_checker_wants_the_whole_answer` |
| Nothing is printed as approved before all parts have ended well, and a full disk behind the output gives status 2. | tests | `test_full_disk_for_the_answer` |
| Settings of the repository and of the user change nothing. | tests | `test_settings_of_the_repository_change_nothing` |
| The repository stays as it is, except for the time of a file. | tests | `test_repository_stays_as_it_is` |
| The script in the README deploys nothing after a refusal, and goes on by itself once the history is repaired. | tests | [tests/readme.py](../tests/readme.py) |

## What we rely on

- **Rattle's compiler and AnTT**, and the proofs of Ed25519 and SHA-512 in [ratchet](https://github.com/BackendCat/ratchet) and SHA-256 in
  [passhash](https://github.com/BackendCat/passhash).
- **Git, Bash and the GNU tools in `/usr/bin`.** Git lists the history, but a commit that it forgets is noticed, since each commit names its parents.
  Git alone decides which commit a tag stands for, and whether a merge is clean.
- **SHA-1**, in most repositories. Two different commits with one ID can be made for much money. Git notices the known way to do that when it
  fetches; this program doesn't look for it. Repositories with SHA-256 don't have the problem.
- **The repository doesn't change** while it is checked and until you build. Whoever can write to it on your server doesn't need to push.

## What we do not promise

- **That a commit is good, or was reviewed.** Somebody on the list signed it, no more.
- **That a commit was meant for this branch, or for now.** A forgotten or unfinished branch is taken if it is signed and comes after BASE. With
  `--allow-clean-merges` it doesn't even have to: a merge without a signature can bring in any signed branch, also one that was deleted, if
  somebody has a copy. If that matters, leave the option out and sign merges. gittuf keeps a record of what was meant for which branch.
- **Who pressed the button of a clean merge,** when, and with which message. Only its files are known to be right.
- **That the author in the commit is the one who signed.** After a rebase they often differ. The output names the key's label in your list.
- **Anything about a key that was stolen or belongs to somebody who left.** Remove the line. Dates in commits don't help, since the
  signer writes them.
- **That BASE is good.** Look at what runs before the first check.
- **Submodules, Git LFS, and what your build downloads.** The signed commit holds only their names. Check them where they are used.
- **A bound on time and memory.** The commits of the whole history are held in memory, and files of more than 2 GB give status 2. So do
  a commit of more than 64 MiB and a folder whose list is longer than 256 MiB. A merge can be made so
  that Git needs long for it.

## Rebuilding a release

In a source checkout on Linux x86-64 with Bazelisk as bazel, Git, curl, zstd, GNU tar, gzip and a C toolchain, `tools/rebuild.sh vX.Y.Z` fetches the tag, checks the pinned Rattle compiler package, builds the program and compares the whole archive byte for byte with the download.

Allow about half an hour and 9 GB free in `TMPDIR` for a rebuild. This estimate comes from one DKIM rebuild.
