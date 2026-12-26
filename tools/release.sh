#!/bin/bash
# Makes the file of a release in `.scratch/release/`: an archive with the script, the program and all licences. Beside it lies its
# SHA-256. This publishes nothing.
# Usage: tools/release.sh VERSION [PROGRAM]
# PROGRAM is what a build with all proofs made. Without it, that build is done first. PASSHASH and RATCHET name the folders of
# these libraries, at the versions in MODULE.bazel.
set -euo pipefail

cd "$(dirname "$0")/.."
version=$1
if [[ -n $(git status --porcelain) ]]; then
  echo "there are changes without a commit, so nobody could make the same release" >&2
  exit 1
fi
if [[ $# -lt 2 ]]; then
  bazel build //program:checker
fi
program=${2:-bazel-bin/program/checker}
if [[ $(file -bL "$program") != *static* ]]; then
  echo "$program needs libraries of the system" >&2
  exit 1
fi

name=git-verify-range-$version-linux-x86_64
out=.scratch/release
rm -rf "${out:?}/${name:?}"
mkdir -p "$out/$name"
install -m 755 "$program" "$out/$name/git-verify-range-checker"
install -m 755 git-verify-range "$out/$name/"
if [[ $("$out/$name/git-verify-range" --version) != "git-verify-range $version" ]]; then
  echo "$program is another version" >&2
  exit 1
fi
tools/licenses.sh "${PASSHASH:-.cache/passhash}" "${RATCHET:-.cache/ratchet}" > "$out/$name/LICENSES-OF-OTHERS.txt"
install -m 644 LICENSE "$out/$name/"

committed=$(git log -1 --format=%ct)

cd $out
# Two runs give the same archive.
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$committed" -c "$name" | gzip -n9 > "$name.tar.gz"
rm -rf "${name:?}"
sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
