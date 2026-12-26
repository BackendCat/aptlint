# What aptlint promises

A proof shows that the code does what is written down. This page is what we wrote down, so that you can see what is missing. Most
promises say what is refused, and a program that refuses everything would keep them. So look also at the rows that say what is taken.

"Proof" means that a build with proofs checks this very sentence for the library that the program uses. The clauses are in
[src/lib.rt](../src/lib.rt), the theorems in [proofs/Reading.antt](../proofs/Reading.antt), the definitions in
[specs/Lib.antt](../specs/Lib.antt). The names of tests are functions in [tests/program.py](../tests/program.py), if no file is named.

## From file to exit status

| Step in a check | How we know |
|---|---|
| Names and files stay put. The system reports read errors. | trusted |
| Find every index, unpack it and compare copies. | tested, with a proof for deflate |
| Turn bytes into lines and fields, or stop at the first broken line. | proved by `read` |
| Check values and relations. Count packages, problems and unread paths across all inputs. | tested |
| Choose the status and final diagnostic from the mode and counts. | proved by [conclusion](../specs/Lib.antt) |
| Add counts to messages, write them and return the status. | tested, with system calls trusted |

One unread index or folder gives 2 and the warning against publication. Otherwise any
problem gives 1 and repair advice for the index or staging folder. Otherwise no packages gives 1 and the
empty index advice. Only the remaining case gives 0 and no final diagnostic.
The proof covers the exact last line for 1 and the suffix after the path
count for 2. Missing a file or forgetting a problem can still turn a refusal
into success. Help and version return 0 on their own. Mixing either with an index path gives 2.

## Before you publish

Run `aptlint --staged --contents ROOT` on the complete repository and keep it unchanged through upload.
If a package has the right length but different bytes, the error points to its `Filename` line.
Restore the intended package or rebuild the indexes. Regenerate all checksums together.

| Promise | Held by | Where |
|---|---|---|
| An index that breaks a rule of [the grammar](../specs/grammar.md) is refused. | proof, and tests for the way from the file to the library | `read`: `good`; `test_cases`, `test_each_form` |
| An index that keeps these rules is not refused for its form. | proof | `read`: `taken` |
| A line that isn't indented never becomes part of the field above it, and an indented one never becomes a field. | proof | `Lines`, `owned` |
| What APT needs to offer and fetch a package is there: `Package`, `Version`, `Architecture`, `Filename`, `Size`, and `SHA256` or `SHA512`. | tests | `test_needed_fields`, `test_values`, [tests/apt.py](../tests/apt.py) |
| APT can read the names of other packages and loses none, in the nine fields where it looks for them. | tests, and `tests/apt.py` | `test_relations` |
| A repository in which APT finds nothing wrong is taken, also with the habits of large publishers that Policy doesn't allow. | tests, and 62 public indexes tried by hand on 2026-12-26 | `test_good_records`, `test_what_working_repositories_do` |
| One version of a package doesn't stand in an index twice with different fields. | tests | `test_same_version_twice`, `test_debian_versions`, [tests/contents.py](../tests/contents.py), `test_contents_same_version_twice` |
| With `--staged --contents`, each package matches every SHA256 and SHA512 in its record. At least one is required. | tests | [tests/contents.py](../tests/contents.py), `test_contents_same_size`, `test_contents_algorithms_and_layouts`, `test_contents_evidence`, `test_contents_one_path_each_record` |
| With `--contents`, an unreadable package gives 1. An unreadable index or an unsupported `Packages.bz2`, `.lz4`, `.lzma` or `.zst` gives 2 even beside a readable copy. | tests | [tests/contents.py](../tests/contents.py), `test_contents_cannot_open`, `test_contents_siblings`, `test_contents_unreadable_sibling` |
| The script in the README signs nothing after a refusal. | tests | [tests/readme.py](../tests/readme.py) |

## Understanding a refusal

| Promise | Held by | Where |
|---|---|---|
| A broken line is the first one in the file. | proof, and tests for its number and reason against a second reader in Python | `read`: `stop`, `first_stop`, `line`; [tests/model.py](../tests/model.py) |
| The message names the package of the line, if the record has a name. | tests | `test_package_of_a_problem` |
| All missing fields and bad values of an index are found in one call, and the first 20 are shown. | tests | `test_all_problems_of_contents` |
| Nothing in an index or in the name of a file can control the terminal through a message. | tests | `test_no_control_bytes_in_messages` |

## Files and folders

| Promise | Held by | Where |
|---|---|---|
| A link that can't be followed gives 2. A missing target outside `dists` is ignored only for non-index names without `--staged`. | tests | `test_unreachable_suite`, `test_suite_seen_first_by_another_name`, `test_missing_link_outside_dists` |
| In a folder, every `Packages`, `Packages.gz` and `Packages.xz` below it is checked, also behind links, and one that can't be read gives status 2. | tests | `test_a_whole_repository`, `test_links`, `test_unreadable` |
| With `--staged`, each relative Filename resolves within a stable root to a regular file of the stated Size. | tests | `test_staged`, `test_staged_root` |
| A compressed index that holds something else than the one beside it is refused. | tests | `test_an_old_packed_form` |
| gzip checks the header CRC if present, the data CRC and the length. | tests | `test_damaged_archives`, `test_gzip_header_crc` |
| A gzip index can have many members, including empty ones. Each member starts with a small buffer that grows with its own output. | tests | `test_many_gzip_members`, `test_growth` |
| Use gzip or plain LZMA2 in xz with CRC64. | proof for deflate (Rattle's zlib example), tests otherwise | `test_gzip_as_others_write_it`, `test_xz_as_others_write_it` |
| If no package is left in anything that was checked, the status is 1. | tests | `test_nothing_at_all` |
| Nothing is written, changed or sent. | nothing: read in the code | |

## Together

| Promise | Held by | Where |
|---|---|---|
| Status 2 wins over 1, and 1 over 0, in whatever order the files come. | tests | `test_unreadable` |
| The status stays right if the output is closed or its disk is full. | tests | `test_output_that_nobody_takes` |
| An empty index is taken if another one of the same call has a package. | tests | `test_nothing_at_all` |

## What we rely on

- **Rattle's compiler and AnTT.** An error there could make a proof worth nothing. The tests don't use them for their expectations.
- **The system** tells when reading fails. In a pipe, the end of the input looks the same whether the program in front was ready or
  broke off. `set -o pipefail` tells them apart.
- **The file stays as it is** until it is signed and copied. aptlint has no lock.
- **APT's behaviour** as of 2026-12-26, in versions 2.6, 2.8, 3.0 and 3.2. If APT gets stricter, an index that is taken here can fail there.

## What we do not promise

- **That a package can be installed.** An index can name a missing `.deb` unless checked with `--staged`, or lack a dependency that the
  program needs. After publishing, install from the repository once on a test computer.
- **That APT will accept every checksum.** Form checks skip empty values. `--contents` rejects empty `SHA256` and `SHA512` fields.
  Even with it, a stale `SHA1` or `MD5sum` still makes APT refuse the download. Only `SHA256` and `SHA512` are compared with the file.
- **That nothing is missing.** The line for each index that is in order has the number of packages. If yours has fewer than yesterday,
  look why.
- **That an indented field is found.** ` Depends: x` below a description is text by the rules, and nobody can tell what was meant.
- **A bound on time and memory.** An index is held in memory whole, with one more byte for each byte. A `.gz` or `.xz` that unpacks to more than
  512 MiB is refused with status 2. Plain text has no limit. The program is for your own indexes.
- **Other files:** `Release`, `Sources`, `Contents`, translations, and the copies in `by-hash`.

## Rebuilding a release

In a source checkout on Linux x86-64 with Bazelisk as bazel, Git, curl, zstd, GNU tar, gzip and a C toolchain, `tools/rebuild.sh vX.Y.Z` fetches the tag, checks the pinned Rattle compiler package, builds the program and compares the whole archive byte for byte with the download.

Allow about half an hour and 9 GB free in `TMPDIR` for a rebuild. This estimate comes from one DKIM rebuild.

## Using another release

The [caller](first-use.md) pins v0.3.1. Within 0.x, public types, error cases
and proof imports may change between minor releases. Rebuild the caller
and its proofs before upgrading. Check any file compatibility promises
separately.
