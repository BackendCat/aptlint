# Guarantees

## Read a binary Packages index

A contract that only describes successful results could let a reader
refuse everything. The library has a total read contract and a converse
theorem. The command adds rules that can refuse valid deb822. Here
"grammar" means the formal [Reading](../specs/Lib.antt) with its
[written profile](../specs/grammar.md). Proof names refer to
[Reading.antt](../proofs/Reading.antt) or [library contracts](../src/lib.rt).
Command test names refer to [check.py](../tests/check.py).

| Promise | Held by | Where |
|---|---|---|
| The library accepts every file in the grammar and rejects every file outside it. | proof | read, taken, accepted |
| Every accepted byte has one role in one field or separator, in its original order. | proof | unique, coverage, owned |
| The same name in different ASCII case cannot occur twice in one accepted stanza. | proof | read, duplicate, Reading, repeat_at |
| At a field start, span counts the name and the whole field including continuations. | proof, and tests for slicing the original input | span, [reader probe](../tests/reader/src/main.rt), [model.check](../tests/model.py) |
| The library gives the first offending line and a reason, including errors at EOF. | proof, and tests for agreement with the written line rules | first_stop, Verdict, line, model.check, test_first_error |
| The command takes a good file, including a final line without LF. | tests | test_good, test_file_and_decoders |
| The command accepts empty input and repeated empty separators. | tests | test_good |
| In content checks the command rejects missing index fields, malformed counts and malformed digest strings listed in the profile. | tests | test_required, test_scalar_shapes |

## Together

| Promise | Held by | Where |
|---|---|---|
| The command accepts the example exports from dpkg-scanpackages, apt-ftparchive, reprepro and aptly before signing. | tests | [publish.sh](../tests/publish.sh) |
| The command accepts equivalent repeats and rejects differing fields for one literal Package, Version and Architecture in a file. | tests | test_identity, test_distant_records |
| A large stanza cannot make the next stanza inherit its field names. | tests | test_many_names |
| With plain stdin, a file, gzip or xz, content errors exit 1 and identify the line and package when available. | tests | test_comparison, test_package_and_line, test_file_and_decoders |
| Missing or unreadable files, usage errors and truncated gzip or xz exit 2 even if a complete record reached the parser. | tests | test_io_status, test_file_and_decoders |
| Success writes nothing. With Bash pipefail a failed producer still stops publication after a valid prefix. | tests | test_good, test_publication_pipe |

## What we rely on

- The Rattle compiler, AnTT checker, UTF-8 and collection contracts must agree with their implementations. A defect could invalidate a result. Rebuild and rerun the checks after toolchain changes.
- Bash, system gzip and xz and the input device must report errors. A silent short read can look like a complete smaller index. Use a trusted PATH and compare expected counts.
- Staging must stay unchanged through signing. A later export can replace the bytes checked. Promote a frozen tree.
- The whole decompressed input, a byte of roles per byte and lookup tables must fit in memory. A 47,377,780 byte synthetic index with 75,000 records used 100,352 KiB peak RSS in the builder command core. Treat any abnormal termination as failure.
- The current profile and status meanings belong to this revision. Review changes here and in the grammar before upgrading.

## What we do not promise

- The command reports grammar failures before checking package contents. An earlier metadata error may appear only on the next run. Fix and repeat. A missing field or conflict points at the record start.
- No proof covers the Bash launcher, diagnostic wording or package policy. Test your staging pipeline with a damaged export. Logs can include the quoted path and printable package names up to 128 bytes. Restrict access to them.
- A valid continuation such as ` Depends: x` in Description remains text. A syntactically valid new field can also be a typo. Compare dependencies, Multi-Arch and Installed-Size with each .deb. Run a resolver separately.
- No cross-index comparison, Debian version equivalence, digest recomputation, path validation, signature check or general Policy audit. Check these on the staged archive. Verify all compressed variants contain identical uncompressed bytes.
- Runtime is linear with usual hash table costs. No worst-case bound for deliberately colliding keys. Limit resources on untrusted inputs. A pipe can block indefinitely. Set a timeout and use pipefail.
