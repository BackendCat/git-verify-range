#!/bin/bash
# Makes the file of a release in `.scratch/release/`: an archive with the script, the program and all licences. Beside it lies its
# SHA-256. This publishes nothing.
# Usage: tools/release.sh VERSION [PROGRAM]
# PROGRAM is what a build with all proofs made. Without it, that build is done first. PASSHASH and RATCHET name the folders of
# these libraries, at the versions in MODULE.bazel.
set -euo pipefail

cd "$(dirname "$0")/.."
umask 022
unset TAR_OPTIONS GZIP POSIXLY_CORRECT
version=$1
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] && grep -Fxq "    version = \"$version\"," MODULE.bazel || {
  echo "expected the version in MODULE.bazel" >&2
  exit 1
}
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
mkdir -p .scratch
out=$(mktemp -d .scratch/pack.XXXXXXXX)
trap 'rm -rf "${out:?}"' EXIT
mkdir "$out/$name"
install -m 755 "$program" "$out/$name/git-verify-range-checker"
install -m 755 git-verify-range "$out/$name/"
if [[ $("$out/$name/git-verify-range" --version) != "git-verify-range $version" ]]; then
  echo "$program is another version" >&2
  exit 1
fi
tools/licenses.sh "${PASSHASH:-.cache/passhash}" "${RATCHET:-.cache/ratchet}" > "$out/$name/LICENSES-OF-OTHERS.txt"

# Only tracked documents, linked files and example inputs belong in the archive.
git -c tar.umask=0022 archive HEAD -- \
  LICENSE README.md CHANGELOG.md docs CONTRIBUTING.md SECURITY.md example/history.bundle example/signers \
  signature/src/lib.rt specs/Lib.antt tests/histories.py tests/merges.py tests/program.py tests/readme.py tests/together/README.md | tar -xf - -C "$out/$name"

mv "$out/$name/example" "$out/$name/examples"

committed=$(git log -1 --format=%ct)
(
  cd "$out"
  tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$committed" -c "$name" | gzip -n9 > "$name.tar.gz"
  sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
  rm -r "${name:?}"
)
# Leave no files from a previous version in the upload.
rm -rf .scratch/release
mv "$out" .scratch/release
trap - EXIT
