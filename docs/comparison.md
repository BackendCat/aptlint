# What survives a bad line?

In the [reported failure](https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=1149125#5),
an unindented line follows Description. APT loses the next dependency.
The report describes the shape. This reconstruction uses invented data.

    Description: sample
    unindented text
    Depends: needed

On this input APT returned a paragraph with no Depends. Python kept
Depends. dpkg, Lintian, both Rust readers and stanza refused the record.
Adding one space before the middle line repairs the boundary.
[Reply 10](https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=1149125#10)
suggests checking at publication. It also points out that a rebuild can
legitimately have changed metadata. The conflict check here stays inside
one index.

## Results on 21 inputs

All stanza entries are refusals with the line number shown. The final
four involve package contents. The other entries are grammar errors.
APT, Python and Rust cells give the value returned by looking up
`Depends`. A fraction gives its paragraph number and the paragraph
count. "lost" means absent. A successful lookup says nothing about
whether the rest of the paragraph survived. "UTF-8" means the Rust
harness could not construct a string. Python logged a decoding fallback
on that row. dpkg and Lintian cells give the parser outcome only.

| Change | stanza line | APT | Python | dpkg | Lintian | Fast | Lossless |
|---|---:|---|---|---|---|---|---|
| #1149125 unindented prose | 6 | lost | needed | refuse | refuse | refuse | refuse |
| orphan continuation | 1 | needed | needed | refuse | refuse | refuse | refuse |
| orphan tab after separator | 11 | needed (1/2) | needed | refuse | refuse | refuse | refuse |
| space-only line | 6 | needed | needed (2/2) | warning | 2 records | needed | refuse |
| tab-only line | 6 | needed | needed (2/2) | warning | 2 records | needed | refuse |
| comment | 6 | lost | needed | refuse | read | needed | needed |
| leading hyphen | 6 | needed | needed | refuse | read | needed | refuse |
| empty name | 6 | needed | needed | refuse | refuse | refuse | refuse |
| space before colon | 6 | needed | needed | read | refuse | needed | needed |
| internal tab in name | 6 | needed | needed | refuse | refuse | needed | refuse |
| non-ASCII name | 6 | needed | needed | read | read | needed | refuse |
| duplicate Depends | 7 | needed | needed | refuse | refuse | other | other |
| case variant | 7 | needed | needed | refuse | read | other | other |
| empty field | 6 | needed | needed | read | read | needed | needed |
| NUL in value | 6 | needed | needed | read | read | needed | needed |
| CRLF | 1 | needed | needed | warning | read | refuse | needed (6/9) |
| broken UTF-8 | 6 | needed | needed | read | read | UTF-8 | UTF-8 |
| folded Version | 2 | needed | needed | refuse | read | needed | needed |
| missing Architecture | 1 | needed | needed | warning | read | needed | needed |
| negative Size | 8 | needed | needed | read | read | needed | needed |
| short SHA256 | 9 | needed | needed | read | read | needed | needed |

The space-only line is particularly easy to miss. The Python lookup
comes from the second paragraph. The package name is in the first.
The duplicate names return opposite values across readers.

## Methods

Use [cases.py](../tests/cases.py) for the exact bytes and
[check.py](../tests/check.py) for command assertions. Run
`python3 -B tests/compare.py` in Debian trixie with python3-apt,
python3-debian, dpkg and lintian installed. The run here used isolated
containers without network access.

- [APT 3.0.4](https://apt-team.pages.debian.net/python-apt/library/apt_pkg.html)
  via apt_pkg.TagFile and TagSection.get. The report used APT 3.2.0.
- [python-debian 1.0.1](https://python-debian-team.pages.debian.net/python-debian/html/api/debian.deb822.html)
  via Deb822.iter_paragraphs with use_apt_pkg=False. The Packages class
  can instead delegate to APT. Whitespace splitting is configurable.
- [dpkg 1.22.22](https://manpages.debian.org/trixie/dpkg-dev/deb822.5.en.html)
  with --no-act --update-avail in a temporary admindir. A warning means
  zero exit status with stderr.
- [Lintian 2.122.0+deb13u1](https://manpages.debian.org/trixie/lintian/Lintian::Deb822.3.en.html)
  via parse_dpkg_control_string with defaults. "read" means one record.
- Jelmer's [deb822-fast 0.2.3](https://docs.rs/deb822-fast/0.2.3/deb822_fast/)
  and [deb822-lossless 0.5.9](https://docs.rs/deb822-lossless/0.5.9/deb822_lossless/struct.Deb822.html)
  using FromStr with default features off. Lossless also has an editing
  API with recovery. For a repeat run put [compare.rs](../tests/compare.rs)
  in src/main.rs of a Rust 2021 binary with the two dependencies pinned
  to these versions. From this repository run the following in Bash.

```sh
(cd tests && python3 -B -c 'import cases, sys
sys.stdout.buffer.write(b"\xfe".join(b for _, b, _ in cases.cases()))') |
  cargo run --quiet --manifest-path "$probe/Cargo.toml"
```

These comparison rows are parser calls. No install, upgrade or signing
was attempted. No parser implementation was copied.
