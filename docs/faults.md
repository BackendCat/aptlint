# The faults, and what each one does

For each message: what the fault does to the users of a repository, and what to repair. Then who else finds it.

## What aptlint refuses

"APT" is what `apt-get` did with a repository that has just this fault, in containers of Debian 12 and 13 and Ubuntu 24.04 and
26.04 (APT 2.6, 3.0, 2.8 and 3.2), as of 2026-12-26. The rows about relations and `Provides` were tried with 2.8.4 and 3.0 only. `apt-get update` says nothing about it unless the table says so.
[tests/apt.py](../tests/apt.py) repeats it.

| Fault | What it does | Repair |
|---|---|---|
| A line without `Name:` | APT takes it for the beginning of the next field's name and **loses that field**. If this is `Depends`, a package comes without what it needs. | If the line goes on with the text above it, put a space in front. |
| A line that begins with `#`, `-` or `:` | With `#`, the same. dpkg refuses all three. | Delete it, or put a space in front. |
| A line of only blanks | python-debian ends the package there, and APT doesn't. So one of them has a package without its last fields. | In a description, write a space and a dot for an empty line. |
| An indented line with no field above it | At the beginning of the file it is ignored. Later, `apt-get update` fails for the whole repository. | Delete it, or give it a field. |
| A field twice in a record | APT and Python take the last one, two readers in Rust the first. dpkg refuses. | Keep one. |
| A carriage return or another control byte | dpkg warns, and readers split the record in different places. | Save the file with Unix line ends. |
| A letter that isn't UTF-8 | Programs in Python that use APT stop with `UnicodeDecodeError`, where they read this field. | Convert the text, as with `iconv -f latin1 -t utf8`. |
| No `Package` | `apt-get update` fails for the whole repository. | |
| No `Version` | The package can't be found. | |
| No `Architecture` | dpkg warns. APT takes the package for one of this computer. | |
| No `Filename`, no `Size`, or a `Size` that isn't a number | It can't be fetched: `Can't find a source`, `Repository is broken`, `Hash Sum mismatch`. | |
| Neither `SHA256` nor `SHA512` | It can't be fetched: `Insufficient information available to perform this download securely`. `MD5sum` isn't enough. | Make the index with a newer tool. |
| A digest with capital letters or another length | It can't be fetched: `Hash Sum mismatch`, even if a second digest is right. | |
| A `Description-md5` of another length | In Debian 12, `apt-get update` fails for everybody: `The package cache file is corrupted`. | Delete it, or make it right. |
| A relation that APT can't read in `Depends`, `Pre-Depends`, `Recommends`, `Suggests`, `Enhances`, `Conflicts`, `Breaks`, `Replaces` or `Provides`: `a,, b`, `a (>= )`, `a (>= 1.0`, `a b`, `a [amd64]` | `apt-get update` fails for the whole repository: `Problem parsing dependency`. APT then says that its lists can't be parsed, and installs nothing from other repositories either. | Write `a, b (>= 1.0) \| c`. Often a variable of the build was empty. |
| A `)` is missing in such a field, and a later relation has one: `a (>= 1.0, b (>= 2.0)` | APT takes `1.0, b (>= 2.0` for the version. If it is content with `a`, it installs the package without `b`. | Write the `)`. |
| A `\|` at the end of such a field: `a \|` | APT takes the names in the next such field for the other choice, and installs the package without `a`, even if they stand in `Replaces`. If no such field follows, `apt-get install` crashes. | Delete the `\|`, or write what was meant. |
| `a (=1)` or `a (1)` at the end of such a field | `apt-get update` fails for the whole repository in APT 2.8. 3.0 reads it. | Put a space behind the `=`. |
| An empty `Provides` | `apt-get update` fails for the whole repository in APT 2.8. 3.0 reads it. | Delete the field. |
| One version twice, with other contents | APT installs either one, and can install it again and again. | Give the new one a new version. |
| `Packages.gz` or `Packages.xz` that isn't `Packages` | APT prefers the compressed one, so users stay with the old index. `gzip -k` without `-f` keeps an old file. | Compress again. |
| No package in any index | Every package is gone from the repository. `dpkg-scanpackages` writes an empty file if it stops at one bad `.deb`. | Look at what the tool said. |

## What it leaves alone

These are against Policy or the description of the format, but APT reads them, and repositories that people use have them:

- a field without a value (HashiCorp, Grafana, GitHub CLI and Caddy, as of 2026-12-26), except `Provides`. So an empty `Depends:` is not found either;
- relations that Policy doesn't allow: a comma at the end, `(> 1)`, `(1.0)`, a version with a space;
- a capital letter in a name. APT offers `Package: Example` as `example`, but never finds it for `Depends: Example`;
- `Provides: a (>= 1)` and `Provides: a | b`. APT warns, and ignores that name;
- a `Multi-Arch`, `Essential`, `Important` or `Protected` with an unknown value. APT warns at each call;
- a name or version of 65,535 bytes or more. APT 2.8 and 3.0 crash at it;
- records that don't begin with `Package` (Charm);
- the same record twice (Jenkins);
- an `Installed-Size` that isn't a number.

Two of these were rules of aptlint until it was tried on public repositories. On 2026-12-26 it read one index of each of these 51, with
275,548 packages together, and refused none: 1Password, Adoptium, AnyDesk, aptly, Brave, Caddy, Charm, Chrome, ClickHouse, cloudflared,
Debian stable and testing, Docker, Elastic, Element, GitHub CLI, GitLab Runner, git-core (a PPA), Grafana, HashiCorp, InfluxData,
Jellyfin, Jenkins, KDE neon, Kubernetes, libcontainers (openSUSE), LLVM, MariaDB, MongoDB, Mozilla, nginx, NodeSource, NVIDIA CUDA,
Opera, PostgreSQL, Proxmox, Raspbian, Rspamd, Signal, Slack, Spotify, Sublime Text, Syncthing, Tailscale, TeamViewer, Tor, Ubuntu for
arm64, VirtualBox, Visual Studio Code, WineHQ and Zabbix.

The rules about relations came later that day. With them it read 62 public indexes with 663,041 packages, and refused none. Debian
sid and experimental, Ubuntu universe, Kali, Devuan and Raspberry Pi OS are among these.

## Which tools let a bad package in

A `.deb` with one fault in its control file, given to each tool of Debian 13, by [tests/tools.py](../tests/tools.py). dpkg-deb
refuses to build most of these, but packages are also made without it.

| Fault in the `.deb` | dpkg-scanpackages 1.22.22 | aptly 1.6.1 | reprepro 5.4.6 | apt-ftparchive 3.0.4 |
|---|---|---|---|---|
| A line of the description not indented | stops | stops | **lets it in** | **lets it in** |
| A comment | repairs it | stops | **lets it in** | **lets it in** |
| `Depends` twice | stops | takes one | **lets it in** | takes one |
| A line of only blanks | repairs it | **lets it in** | **lets it in** | **lets it in** |
| Windows line ends | repairs them | repairs them | repairs them | **lets them in** |
| A letter in Latin-1 | **lets it in** | **lets it in** | **lets it in** | **lets it in** |
| No `Version` or no `Architecture` | **lets it in** | stops | stops | **lets it in** |

aptlint refused every index that a fault was let into. A script that copies the output of `dpkg-deb -f` lets in all of them.

## What other readers do

The value of `Depends` that each reader found, in a record that needs `needed`. For dpkg and Lintian, whether they took the file.
"1/2" is the first of two records that the reader made of one.

| Fault | APT 3.0.4 | python-debian 1.0.1 | dpkg 1.22.22 | Lintian::Deb822 2.122 | deb822-fast 0.2.3 | deb822-lossless 0.5.9 |
|---|---|---|---|---|---|---|
| A line without `Name:` | **lost** | needed | refuses | refuses | refuses | refuses |
| An indented line at the beginning | needed | needed | refuses | refuses | refuses | refuses |
| An indented line after an empty one | needed, 1/2 | needed | refuses | refuses | refuses | refuses |
| A line of only a space, or a tab | needed | needed, 2/2 | warns | 2 records | needed | refuses |
| A comment | **lost** | needed | refuses | takes | needed | needed |
| `-Bad: x` | needed | needed | refuses | takes | needed | refuses |
| `: x` | needed | needed | refuses | refuses | refuses | refuses |
| `Field : x` | needed | needed | takes | refuses | needed | needed |
| A tab in a name | needed | needed | refuses | refuses | needed | refuses |
| A letter outside ASCII in a name | needed | needed | takes | takes | needed | refuses |
| `Depends: other` before it | needed | needed | refuses | refuses | **other** | **other** |
| `dEpEnDs: other` before it | needed | needed | refuses | takes | **other** | **other** |
| A zero byte in a value | needed | needed | takes | takes | needed | needed |
| Windows line ends | needed | needed | warns | takes | refuses | needed, 6/9 |
| A byte that isn't UTF-8 | needed | needed | takes | takes | takes no bytes | takes no bytes |
| `Version` on a second line | needed | needed | refuses | takes | needed | needed |
| No `Architecture` | needed | needed | warns | takes | needed | needed |
| `Size: -1`, or 63 digits of SHA-256 | needed | needed | takes | takes | needed | needed |

These readers have other tasks than a check before publishing, and several of them read on by intention. The records are in
[tests/cases.py](../tests/cases.py), the calls in [tests/compare.py](../tests/compare.py) and [tests/compare.rs](../tests/compare.rs).
APT was called by `apt_pkg.TagFile`, python-debian by `Deb822.iter_paragraphs` without APT, dpkg by `--update-avail`.

## A complete staging folder

With `aptlint --staged ROOT`, status 1 also covers a missing file, a directory
in its place, a path outside the root or a file of the wrong length.
Read the quoted Filename relative to ROOT. Check that the publish job
has finished copying the pool and that the index and pool belong together.
A matching length cannot tell you whether the bytes have changed.
Aptly users can run this after publishing to a private folder and before
making it public. For an index alone, omit `--staged`.

Run `aptlint --staged --contents ROOT` to catch a replacement of the same length.
Status 1 means the file could not be read or did not match the index, or another
check failed. Restore the intended package or rebuild the indexes from the
intended pool. Rebuild all digests. APT 2.8.4 rejects stale SHA1 or MD5sum. APT 3.3.9 ignores them.
For aptly use `aptly publish snapshot -skip-bz2 NAME` with your snapshot name.
Check Release separately. Keep writers off the tree until the upload finishes.
