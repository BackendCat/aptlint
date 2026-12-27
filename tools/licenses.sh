#!/bin/bash
# Prints the licences of all code by others that the built program contains.
# Rattle's library is linked into each program. Not every part of it is in this one, but all its licences are given, since
# that is simpler to keep true than a choice.
set -euo pipefail
shopt -s lastpipe  # Keep the table of printed texts across pipelines.

unset CDPATH
cd "$(dirname "$0")/.."
upstream=.cache/upstream

echo "The program is under the MIT license, in the file LICENSE beside this one."
echo "It includes code from Rattle, its zlib example, passhash and RustCrypto."

# The same text often lies in several folders.
declare -A printed
print() {
  hash=$(sha256sum < "$2")
  printf '\n%s\n%s\n\n' "$(printf '=%.0s' {1..80})" "$1"
  if [[ -n ${printed[$hash]:-} ]]; then
    echo "The same text as for ${printed[$hash]}."
    return
  fi
  printed[$hash]=$1
  cat "$2"
}
print "Rattle, https://github.com/anthropics/rattle" $upstream/LICENSE
print "Rattle: NOTICE" $upstream/NOTICE
print "Rattle: rattle/NOTICE" $upstream/rattle/NOTICE
find $upstream/rattle/library $upstream/rattle/examples/zlib $upstream/rattle/third_party/{bumpalo,crossbeam,fdlibm,flume,rustix,lean-zip,fdeflate,image-webp,libdeflate,miniz_oxide,zlib,zlib-ng,zlib-rs,zstd} -type f \
  \( -path '*/third_party/*' -o -path '*/zlib/*' \) ! -name '*.rt' \
  \( -iname '*license' -o -iname 'license*' -o -iname 'copying*' -o -iname 'authors' -o -iname 'copyright*' -o -iname 'notice*' \) -print0 | LC_ALL=C sort -z |
  while IFS= read -r -d '' file; do
    print "Rattle: ${file#"$upstream/"}" "$file"
  done

# From the passhash commit in MODULE.bazel. Keep both notices with the release recipe.
print "passhash, https://github.com/BackendCat/passhash (LICENSE)" tools/licenses/passhash/LICENSE
print "RustCrypto SHA-2 port in passhash (hashing/licenses/sha2-MIT)" tools/licenses/passhash/hashing/licenses/sha2-MIT
