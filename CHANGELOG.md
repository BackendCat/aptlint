# Changelog

## 0.3.2

- Check each gzip header CRC and read long chains of members in linear time.
- Reuse the gzip output buffer as it grows. If there is too little memory
  for the index or its byte roles, report the problem and return status 2.
- Report nonregular indexes and count overlapping inputs correctly.

- An index could pass with different packages for the same Debian version
  if the version numbers were written differently. Conflicts such as
  `1` and `1-0` now give status 1.
- If `--contents` is out of place, aptlint now shows the correct call,
  `aptlint --staged --contents ROOT`. The status is still 2.

## 0.3.1 - 2026-12-26

- A suite behind a broken or inaccessible link could be skipped even when
  aptlint returned 0. The scan now names the path and returns 2. With
  `--staged`, a broken link anywhere in the tree stops publication.
- Mixing `--help`, `-h` or `--version` with a path could skip all checks and
  return 0. Use these options on their own. A mixed call now returns 2.

## 0.3.0 - 2026-12-26

- Run `aptlint --staged --contents ROOT` before signing to catch a wrong package
  even when its size matches. It checks every SHA256 and SHA512 in each record.
  A mismatch or an unreadable package gives status 1.
- With `--contents`, an unsupported `Packages.bz2`, `.lz4`, `.lzma` or `.zst`
  gives status 2 even beside a readable copy. Existing calls keep their behaviour.
- Rattle callers need the [passhash override](docs/library.md#using-it) in their root module.

## 0.2.1 - 2026-12-26

- Check files and sizes in a staged repository with `--staged ROOT`.
- Refuse compressed indexes above 512 MiB unpacked with status 2.
- Repair the test that plants an early stop after one problem.
- Add optional unproved archives for Apple silicon, Intel Macs, ARM64 Linux
  and older x86-64 Linux processors. See [installation](docs/portable.md).
- The proved x86-64 Linux archive ships independently.

## 0.2.0 - 2026-12-26

Tagged but never published. The test for stopping early did not build.

Run `aptlint --staged ROOT` on a complete local repository to catch
missing files and wrong sizes. The ordinary index check stays the same.
Long lists of conflicts count every problem without looking up line
numbers for those beyond the first twenty.

## 0.1.1 - 2026-12-26

- **`aptlint` 0.1.0 let through an index that no APT can read.** It looked at no `Depends`, so `Depends: a,, b` or `Depends: a (>= )`
  got the status 0. `apt-get update` fails at such a line for the whole repository. The nine fields with names of other packages are
  checked now, and an empty `Provides` is refused, which APT 2.8 can't read. Check your repository again if you used 0.1.0.
- A lost `)`, as in `Depends: a (>= 1.0, b (>= 2.0)`, is refused. APT installs such a package without `b`.
- A `|` at the end, as in `Depends: a |`, is refused. APT installs such a package without `a`, or crashes.
- The archive also holds the licences of bumpalo, crossbeam, fdlibm, flume and rustix, which were missing, and the README, its
  documents and a `Packages` file with one missing space.

## 0.1.0 - 2026-12-26

The first version. [docs/guarantees.md](docs/guarantees.md) lists what it promises, and what holds each promise.

- `aptlint` checks each `Packages`, `Packages.gz` and `Packages.xz` of a repository, given as a folder, as files or through a pipe.
  Its status is 0 if all can be published, 1 if something is wrong, and 2 if something could not be read.
- The library has `read`, `field` and `line` for the form of an index, with proofs.
