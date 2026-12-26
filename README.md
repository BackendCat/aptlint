# aptlint

The [GitHub Action](#in-github-actions) now stops with status 2 if a gzip or xz index expands beyond 512 MiB.

Why does APT miss a dependency you listed in your repository?
Before you publish, `aptlint` points to lines in the `Packages` index that can hide `Depends`.

To use it in your own Rattle project, copy the [complete example](docs/first-use.md) and build it. Before you move to a newer version, read [what can change](docs/guarantees.md#using-another-release).

In a proved [Rattle](https://github.com/anthropics/rattle) build, the reader accepts exactly [this grammar](specs/grammar.md) and identifies the first broken line.
The proof also checks the final decision. Given the counts, any unread path, any problem or no packages means failure.
Tests cover the counts and the checks on dependencies.

By default only the indexes are checked. `--staged` also checks package paths and sizes.
A different file of the same size or an old `Release` file can still pass. Test a download after publishing.

[![proved build](https://github.com/BackendCat/aptlint/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/aptlint/actions/workflows/proved.yml)
[![Linux and macOS](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

## Example

Run this in the staging folder to check its indexes and subfolders.
In the index made by the script below, line 14 hides `Depends`. The shorter [Install](#install) example has the same error on line 3.
Indent `It keeps old versions.` by one space in the package description. `Name:` stands for any field name.

```sh
aptlint .
```

<!-- publish says -->
```text
./Packages:14: package backup-tool: this line has no `Name:`, so APT can lose the field below it. If it belongs to the text above it, put a space in front of it
    It keeps old versions.
aptlint: 1 problem. Do not publish this.
An index is copied from the control files in the .deb files. Repair or remove the package, then make the index again.
```

**Without the check your users find it.** `apt-get update` says nothing. APT takes that line and `Depends` for the name of one field, so it doesn't know what the package needs. The installation stops halfway, with `dependency problems - leaving unconfigured`, or with `field name 'It' must be followed by colon` if the `.deb` has the same fault. [Debian bug 1149125](https://bugs.debian.org/1149125) is about such a repository.

Put the check before the signature in the script that builds your repository.

<!-- publish -->
```bash
#!/bin/bash
set -euo pipefail
cd /srv/staging                   # not the folder that is served
apt-ftparchive packages pool > Packages
gzip -9kf Packages
aptlint .                         # ends the script if something is wrong
apt-ftparchive release . > Release
gpg --yes --clearsign --output InRelease Release
```

If all is well, it prints a line for each index, and the script goes on:

```text
./Packages: 2 packages, the same in Packages.gz
```

## In GitHub Actions

With your Debian packages in `pool/`, check the staged indexes before signing or uploading.
Look in the job summary for the broken line.

```yaml
name: aptlint
on: push
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - run: |
          mkdir stage
          cp -a pool stage/
          cd stage
          dpkg-scanpackages --multiversion pool > Packages
          gzip -k Packages
      - uses: BackendCat/aptlint@119b3cc1296ca28247ce9898e9db0f57c3b6edf5
        with:
          path: stage
```

The Action runs aptlint 0.2.1. The 512 MiB limit applies to each compressed index after unpacking.
If your workflow still uses 0.1.1, update the revision after `@`. That version can exhaust memory on a small compressed file.
Both versions can report success with missing or wrong-sized packages. To check those too, run `aptlint --staged stage` on the complete repository.

If you already generate indexes, use just the last step. Give it the staging folder
to compare the plain and compressed copies. Publish only after status 0.

## Install

The proved build is for x86-64 Linux with AVX2.
[Mac, ARM Linux and older PCs](docs/portable.md) have optional `-unproved` downloads.
Unproved means this build lacks Rattle's compiler proof.
For these files set `file` as in [Download and check](docs/portable.md#download-and-check), then run
`gh attestation verify "$file" --repo BackendCat/aptlint --source-ref refs/tags/v0.2.1 --signer-workflow BackendCat/aptlint/.github/workflows/unproved.yml`.

### Proved build

You need x86-64 Linux and a processor with AVX2: `grep -c avx2 /proc/cpuinfo` prints more than 0. The program is one file and needs no glibc or other libraries. It was tried on Debian 12 and 13 and Ubuntu 24.04 and 26.04.

The last line gives it a small index with the same mistake:

<!-- script -->
```sh
curl -fLO "https://github.com/BackendCat/aptlint/releases/download/v0.2.1/aptlint-0.2.1-linux-x86_64.tar.gz{,.sha256}" &&
  sha256sum -c aptlint-0.2.1-linux-x86_64.tar.gz.sha256 &&
  tar -xf aptlint-0.2.1-linux-x86_64.tar.gz &&
  cd aptlint-0.2.1-linux-x86_64 &&
  ./aptlint - < examples/Packages
```

<!-- output -->
```text
standard input:3: package backup-tool: this line has no `Name:`...
    It keeps old versions.
aptlint: 1 problem. Do not publish this.
An index is copied from the control files...
```
<!-- status 1 -->

On Debian or Ubuntu, `./aptlint /var/lib/apt/lists/*_Packages` checks uncompressed indexes that APT has already fetched.
If APT stores only `.lz4` copies, the pattern matches nothing. Use a plain, gzip or xz index from the repository instead. `sudo install aptlint /usr/local/bin/` puts it on your path.

Whether GitHub built the archive from this repository: `gh attestation verify aptlint-0.2.1-linux-x86_64.tar.gz --repo BackendCat/aptlint`, in the folder where you began.

## Use

| Call | |
|---|---|
| `aptlint --staged ROOT` | Also check each package path and byte count in one complete local repository. |
| `aptlint FOLDER` | Checks every `Packages`, `Packages.gz` and `Packages.xz` in the folder and below. |
| `aptlint FILE...` | Checks these files. |
| `make-index \| aptlint -` | Checks what comes from a pipe. Without `set -o pipefail`, nobody notices if `make-index` breaks off. |

| Status | |
|---|---|
| 0 | No problem found in the indexes checked. |
| 1 | Something is wrong. It is on standard error, with its line. |
| 2 | An index could not be read, or the call is wrong. |

Publish only after 0.

**aptly and reprepro** sign in the same step that writes the index. So let them write to a folder that isn't served, check that, and then copy it:

```bash
reprepro -b /srv/staging includedeb stable new.deb &&
aptlint --staged /srv/staging &&
rsync -a /srv/staging/pool server:/srv/repository/ &&
rsync -a /srv/staging/dists server:/srv/repository/
```

Give `--staged` the directory containing both `dists` and `pool`, or the root of a flat repository.
For aptly, use the public prefix, such as `~/.aptly/public/private`. For Pages, check the tree you will upload.
A deb missing after concurrent publication can leave an index that looks fine by itself.
The error points to its `Filename` line. Restore the file or regenerate the index.

Freeze the tree from the start of the check through upload. There is no lock or snapshot.
A file can disappear after it was checked and the run can still return 0.
Indexes must be regular files. Index and directory links must stay inside the root.
A link to a package must also resolve there. A package name must be relative, without `..`.
A leading `./` works. The package must be a regular file.
Keep using `aptlint dists` for an index copy or a pool hosted elsewhere.

## What it finds

- broken lines, comments, a repeated field, Windows line ends, text that isn't UTF-8;
- a package missing `Version`, `Architecture`, `Filename` or `Size`, missing both `SHA256` and `SHA512`, or with a malformed digest;
- a `Depends` or another list of packages that APT can't read, which stops `apt-get update` for everybody;
- one version of a package twice, with different contents;
- a `Packages.gz` or `Packages.xz` that holds something else than `Packages`;
- a repository in which no package is left, as when `dpkg-scanpackages` stopped and the script went on.

[Each fault and its repair](docs/faults.md).

**Wrong alarms.** It refused none of 62 public indexes with 663,041 packages, such as those of Debian, PostgreSQL, Docker and HashiCorp (2026-12-26).

## Compared to

- **dpkg-scanpackages** and **aptly** stop at the package of the example by themselves. If you use only these, you gain less. `reprepro` and `apt-ftparchive` let [nearly every fault](docs/faults.md#which-tools-let-a-bad-package-in) in.
- **[Lintian](https://lintian.debian.org)** looks into a `.deb` and knows hundreds of rules for good packages. Its reader `Lintian::Deb822` finds the line of the example in an index too, but no missing field or bad digest.
- **`apt-get update`** on a test computer finds an index that can't be read at all, but not this fault.

## Guarantees

aptlint is written in [Rattle](https://github.com/anthropics/rattle), a language like Rust with a proof checker. A build with proofs checks that the reader takes a file exactly if it has [this form](specs/grammar.md), that each byte then belongs to one field or an empty line, and that a refusal names the first fault.

The decision from the totals and the final warning text are proved. Tests cover finding files, missing fields, digests, the totals and writing the messages. [Each promise and what holds it](docs/guarantees.md).

## Limits

- On one Linux builder, Debian trixie main for amd64 (68,829 packages, 57 MB) took 0.21 seconds and 116 MiB as text or 0.69 seconds and 121 MiB as `.xz`.
- By default it reads indexes only. Even with `--staged` it checks file metadata only.
  It cannot detect a same-size swap, an old `Release` file, a broken URL or a failed upload.
  Test a download from the published site separately.
- A `Packages.gz` or `.xz` that unpacks to more than 512 MiB is refused with status 2. Earlier versions could use several gigabytes of memory on a small compressed file.
- `Packages.bz2`, `.zst`, `.lzma` and `.lz4` aren't read, and nothing is said about them beside a `Packages`.
- An empty `Depends:` and names of missing packages can pass. Check [capital letters in package names and unusually long fields](docs/faults.md) separately.
  A name or version of 65,535 bytes can stop APT 2.8 and 3.0 even if the index passes.
- An index of 76 MB takes 0.2 seconds and 150 MB of memory on a laptop, and 0.7 seconds as `.xz`.

## Documentation

- [Each fault, what it does and who finds it](docs/faults.md)
- [What aptlint promises](docs/guarantees.md)
- [The library, for programs in Rattle](docs/library.md)
- [How to build, prove and test](CONTRIBUTING.md)

Did it find something, or miss something? [Tell us](https://github.com/BackendCat/aptlint/issues)

## License

MIT, see [LICENSE](LICENSE). The licences of Rattle's parts in the program are in the archive of each release.

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
