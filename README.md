# aptlint

Checks the `Packages` files of your own apt repository before you sign and publish them.<br>
It finds what APT doesn't report, such as a line that makes a package lose its `Depends`.

[![proved build](https://github.com/BackendCat/aptlint/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/aptlint/actions/workflows/proved.yml)
[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

## Example

A script that makes a repository, with the check in front of the signature:

<!-- script -->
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

One package was made by a tool that forgot to indent the second line of the description. `apt-ftparchive` copies that and is content. Then:

<!-- output -->
```text
./Packages:14: package backup-tool: this line has no `Name:`, so APT can lose the field below it. If it belongs to the text above it, put a space in front of it
    It keeps old versions.
aptlint: 1 problem. Do not publish this.
```

**Without the check your users find it.** `apt-get update` says nothing. APT takes that line and `Depends` for the name of one field, so it doesn't know what the package needs. The installation stops halfway, with `dependency problems - leaving unconfigured`, or with `field name 'It' must be followed by colon` if the `.deb` has the same fault. [Debian bug 1149125](https://bugs.debian.org/1149125) is about such a repository. An APT developer [answers there](https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=1149125#10) that ideally the publisher's own tests catch it.

If all is well, it prints a line for each index, and the script goes on:

```text
./Packages: 2 packages, the same in Packages.gz
```

## Install

You need x86-64 Linux and a processor with AVX2, which most have since 2013 (`grep -c avx2 /proc/cpuinfo` doesn't print 0). The program is one file and needs no glibc or other libraries. It was tried on Debian 12 and 13 and Ubuntu 24.04 and 26.04.

```sh
curl -LO https://github.com/BackendCat/aptlint/releases/download/v0.1.0/aptlint-0.1.0-linux-x86_64.tar.gz
curl -LO https://github.com/BackendCat/aptlint/releases/download/v0.1.0/aptlint-0.1.0-linux-x86_64.tar.gz.sha256
sha256sum -c aptlint-0.1.0-linux-x86_64.tar.gz.sha256 && tar -xf aptlint-0.1.0-linux-x86_64.tar.gz
sudo install aptlint-0.1.0-linux-x86_64/aptlint /usr/local/bin/
```

Whether GitHub built it from this repository: `gh attestation verify aptlint-0.1.0-linux-x86_64.tar.gz --repo BackendCat/aptlint`.

## Use

| Call | |
|---|---|
| `aptlint FOLDER` | Finds every `Packages`, `Packages.gz` and `Packages.xz` in the folder and below, and checks each. Those that lie together have to hold the same. |
| `aptlint FILE...` | Checks these files. |
| `make-index \| aptlint -` | Checks what comes from a pipe. Write `set -o pipefail` in the script, or a `make-index` that breaks off can go unnoticed. |

| Status | |
|---|---|
| 0 | Every index can be published. |
| 1 | Something is wrong. Each problem is on standard error, with its line. |
| 2 | An index could not be read, or the call is wrong. |

Publish only after 0. Any other end, also a signal, means no.

**aptly and reprepro** sign in the same step that writes the index. So let them write to a folder that isn't served, check it, and copy it to the server afterwards:

```bash
reprepro -b /srv/staging includedeb stable new.deb
aptlint /srv/staging/dists
rsync -a /srv/staging/dists /srv/staging/pool server:/srv/repository/
```

## What it finds

- broken lines, comments, a field that stands twice, Windows line ends, text that isn't UTF-8;
- a package without `Version`, `Architecture`, `Filename`, `Size` or `SHA256`, and digests that can't be right;
- one version of a package twice, with different contents;
- a `Packages.gz` or `Packages.xz` that holds something else than `Packages`;
- a repository in which no package is left.

[Each fault, what it does to your users, and the repair](docs/faults.md).

**Wrong alarms.** It refused none of 51 public indexes with 275,548 packages, such as those of Debian, PostgreSQL, Docker and HashiCorp (2026-12-26). If it refuses one that APT reads well, please [open an issue](https://github.com/BackendCat/aptlint/issues).

## Compared to

- **dpkg-scanpackages** and **aptly** stop at the package of the example by themselves. If you use only these, you gain less. If it stops, its output is empty, and a script without `set -e` publishes that. `reprepro` and `apt-ftparchive` let [nearly every fault](docs/faults.md#which-tools-let-a-bad-package-in) in.
- **[Lintian](https://lintian.debian.org)** looks into a `.deb` and knows hundreds of rules for good packages. Its reader `Lintian::Deb822` finds the line of the example in an index too, but not a missing field or a bad digest.
- **`apt-get update`** on a test computer finds an index that can't be read at all, but not the fault of the example.

## Guarantees

aptlint is written in [Rattle](https://github.com/anthropics/rattle), a language like Rust with a proof checker. A build with proofs checks that the reader takes a file exactly if it has [this form](specs/grammar.md), that each byte then belongs to one field or an empty line, and that a refusal names the first fault.

The rest of the program is tested, not proved: missing fields, digests, files and messages. [Each promise and what holds it](docs/guarantees.md).

## Limits

- It reads indexes only. It doesn't see that a `.deb` is missing or another one, or that `Release` is old.
- `Packages.bz2`, `.zst`, `.lzma` and `.lz4` aren't read. If one lies beside a `Packages`, only the others are checked.
- An empty `Depends:` is taken, since empty fields are common.
- An index of 76 MB takes 0.2 seconds and 150 MB of memory on a laptop, and 0.7 seconds as `.xz`.

## Documentation

- [Each fault, what it does and who finds it](docs/faults.md)
- [What aptlint promises](docs/guarantees.md)
- [The library, for programs in Rattle](docs/library.md)
- [How to build, prove and test](CONTRIBUTING.md)

## License

MIT, see [LICENSE](LICENSE). The program contains parts of Rattle under Apache-2.0 and other licences, which are in the archive of each release.
