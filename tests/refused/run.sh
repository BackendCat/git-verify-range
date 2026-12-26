#!/bin/bash
# Plants one bug after another in a copy of the code. Each patch in `proofs/` has to be refused by the proved build, and each
# in `tests/` has to build and then make a test fail. The copy as it is has to pass, or that would say nothing.
# Usage: tests/refused/run.sh [PATCH...]
# RATTLE_BUILD is the command that builds a label. If another workspace builds it, MODULE goes before the label, and OUTPUT is
# the folder for this module below that workspace's bazel-bin.
set -euo pipefail
cd "$(dirname "$0")/../.."

build=${RATTLE_BUILD:-bazel build --noshow_progress}
work=tests/refused/work
log=$(mktemp)
trap 'rm -rf "$log" "${work:?}"' EXIT

copy() {
  rm -rf "${work:?}"
  mkdir "$work"
  cp -r src specs proofs sha1 objects signature program BUILD.bazel git-verify-range "$work"
  find "$work" -name BUILD.bazel -exec sed -i "s#\"//:#\"//$work:#; s#\"//\(objects\|sha1\|signature\)\"#\"//$work/\1\"#" {} +
}
builds() { $build "${MODULE:-}//$work/program:checker" > "$log" 2>&1; }
passes() {
  cp -f "${OUTPUT:-bazel-bin}/$work/program/checker" "$work/git-verify-range-checker"
  for test in program merges; do GIT_VERIFY_RANGE=$work/git-verify-range python3 -B tests/$test.py > "$log" 2>&1 || return; done
}

copy
{ builds && passes; } || { cat "$log" >&2; echo "fails without a patch" >&2; exit 1; }

[ $# -gt 0 ] || set -- tests/refused/{proofs,tests}/*.patch
failed=0
for patch in "$@"; do
  copy
  patch --quiet -d "$work" -p1 < "$patch"
  if [[ $patch == */proofs/* ]]; then
    if builds; then echo "accepted: $patch" >&2; failed=1; continue; fi
    why="doesn't prove"
  else
    builds || { cat "$log" >&2; echo "$patch doesn't build" >&2; failed=1; continue; }
    if passes; then echo "not found by any test: $patch" >&2; failed=1; continue; fi
    why="^(FAIL|ERROR): "
  fi
  grep -qE "$why" "$log" || { cat "$log" >&2; echo "$patch: refused, but not for the bug" >&2; failed=1; continue; }
  echo "found: $(basename "$patch" .patch): $(grep -m1 -E "$why" "$log" | cut -c1-110)"
done
exit $failed
