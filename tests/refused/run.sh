#!/bin/bash
# Plants one bug after another in a copy of the code. Each patch in `proofs/` has to be refused by the proved build, and each
# in `tests/` has to build and then make `tests/program.py` fail. The copy as it is has to pass, or that would say nothing.
# Usage: tests/refused/run.sh [PATCH...]
# Run tests/refused/run.sh --check to test patch contexts without building.
# RATTLE_BUILD is the command that builds a label, and MODULE goes before the label if another workspace builds it.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/../.."

# Another test may fail for an unrelated reason. Require the one that exercises this change.
expected() {
  local name=${1##*/} test
  test=$(awk -v name="${name%.patch}" '$1 == name {print $2}' tests/refused/expected)
  [[ $test =~ ^[a-z0-9_]+$ ]] || { echo "Name the test for $1 in tests/refused/expected" >&2; return 1; }
  echo "^FAIL: test_$test "
}

if [[ ${1:-} == --check ]]; then
  for patch in tests/refused/{proofs,tests}/*.patch; do
    dir=.
    if [[ $patch == tests/refused/tests/* ]]; then dir=cli; expected "$patch" >/dev/null; fi
    patch --dry-run --batch --forward --fuzz=0 --quiet -d "$dir" -p1 < "$patch" || {
      echo "Check the context in $patch" >&2
      exit 1
    }
  done
  exit 0
fi

build=${RATTLE_BUILD:-bazel build --noshow_progress}
work=tests/refused/work
program=bazel-bin/$work/cli
log=$(mktemp)
trap 'rm -rf "$log" "${work:?}"' EXIT

copy() {
  rm -rf "${work:?}"
  mkdir "$work"
  if [ "$1" = proofs ]; then cp -r src specs proofs BUILD.bazel "$work"; else cp -r cli/. "$work"; fi
}
builds() {
  if [ "$1" = proofs ]; then target=aptlint; else target=cli; fi
  $build "${MODULE:-}//$work:$target" > "$log" 2>&1
}
passes() { APTLINT=$program python3 -B tests/program.py > "$log" 2>&1; }

for kind in proofs tests; do
  copy $kind
  { builds $kind && { [ $kind = proofs ] || passes; }; } || { cat "$log" >&2; echo "$kind: fails without a patch" >&2; exit 1; }
done

[ $# -gt 0 ] || set -- tests/refused/{proofs,tests}/*.patch
failed=0
for patch in "$@"; do
  kind=$(basename "$(dirname "$patch")")
  copy "$kind"
  patch --quiet -d "$work" -p1 < "$patch"
  if [ "$kind" = proofs ]; then
    if builds proofs; then echo "accepted: $patch" >&2; failed=1; continue; fi
    grep -q "doesn't prove" "$log" || { cat "$log" >&2; echo "$patch: refused, but not by a proof" >&2; failed=1; continue; }
  else
    builds tests || { cat "$log" >&2; echo "$patch doesn't build" >&2; failed=1; continue; }
    if passes; then
      echo "not found by any test: $patch" >&2; failed=1; continue
    else
      status=$?
    fi
    why=$(expected "$patch")
    if [ "$status" != 1 ] || ! grep -q "$why" "$log" || ! grep -q '^FAILED (failures=' "$log" || grep -q '^ERROR: ' "$log"; then
      cat "$log" >&2
      echo "$patch: expected an assertion failure matching $why" >&2
      failed=1
      continue
    fi
  fi
  if [ "$kind" = proofs ]; then why="doesn't prove"; fi
  echo "found: $(basename "$patch" .patch): $(grep -m1 -E "$why" "$log" | cut -c1-110)"
done
exit $failed
