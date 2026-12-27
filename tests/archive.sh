#!/bin/bash
# Same arguments as tools/release.sh. Leave the checked files for upload.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/.."
name=aptlint-$1-linux-x86_64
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

cmp tests/contents.py "$folder/tests/contents.py"
for notice in "passhash, https://github.com/BackendCat/passhash" "The RustCrypto Project Developers"; do
  grep -qF "$notice" "$folder/LICENSES-OF-OTHERS.txt"
done

cd "$folder"
env -i HOME="$work/home" PATH=/usr/bin:/bin LC_ALL=C bash -euo pipefail <<'CHECK'
status=0
./aptlint - < examples/Packages > actual 2>&1 || status=$?
test "$status" = 1
diff -u - actual <<'EXPECTED'
standard input:3: package backup-tool: this line has no `Name:`, so APT can lose the field below it. If it belongs to the text above it, put a space in front of it
    It keeps old versions.
aptlint: 1 problem. Do not publish this.
An index is copied from the control files in the .deb files. Repair or remove the package, then make the index again.
EXPECTED
CHECK
