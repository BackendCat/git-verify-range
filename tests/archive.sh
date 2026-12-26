#!/bin/bash
# Same arguments as tools/release.sh. Leave the checked files for upload.
set -euo pipefail
cd "$(dirname "$0")/.."
name=git-verify-range-$1-linux-x86_64
work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT

tools/release.sh "$@"
mv .scratch/release "$work/first"
(umask 077; TAR_OPTIONS=--format=posix GZIP=-1 POSIXLY_CORRECT=1 tools/release.sh "$@")
diff -r "$work/first" .scratch/release
assets=$PWD/.scratch/release
first=$work/first/$name.tar.gz
tools/compare-archives.sh "$first" "$assets/$name.tar.gz"
# Change just one byte of the gzip timestamp. All members still match.
printf '\001' | dd of="$first" bs=1 seek=4 conv=notrunc status=none
if tools/compare-archives.sh "$first" "$assets/$name.tar.gz" > "$work/report"; then
  echo "the comparison missed a changed byte" >&2
  exit 1
fi
grep -qF "$(sha256sum "$first")" "$work/report"
(cd "$assets" && sha256sum -c "$name.tar.gz.sha256")
mkdir "$work/empty" "$work/home"
tar -xf "$assets/$name.tar.gz" -C "$work/empty"
folder=$work/empty/$name
cmp README.md "$folder/README.md"
cmp LICENSE "$folder/LICENSE"
git ls-files -z docs | while IFS= read -r -d '' file; do cmp "$file" "$folder/$file"; done
for project in bumpalo crossbeam fdlibm flume rustix; do
  grep -qF "third_party/$project/" "$folder/LICENSES-OF-OTHERS.txt"
done

cd "$folder"
env -i HOME="$work/home" PATH=/usr/bin:/bin LC_ALL=C bash -euo pipefail <<'CHECK'
git clone -q examples/history.bundle app
base=$(git -C app rev-parse HEAD~2)
tip=$(git -C app rev-parse HEAD)
status=0
./git-verify-range "$base..$tip" --repo app --signers examples/signers > actual 2>&1 || status=$?
test "$status" = 1
diff -u - actual <<'EXPECTED'
ok      b658eeda725465f10b1c3ea10c23adee4ca02fa7  ann@example.org  "Round the tax per line"
REFUSED 0244da4ce05200827ef415c18a74ae7ff687a4ca  not signed  "Update dependencies"
REFUSED: 1 of 2 new commits. Don't build b658eeda725465f10b1c3ea10c23adee4ca02fa7
EXPECTED
CHECK
