# stanza

Check a Debian binary Packages index before signing Release. A missing
space in Description can hide the next Depends from APT. stanza stops
with the file, line, package when known and a suggested repair.

```bash
set -euo pipefail
dpkg-scanpackages pool > "$stage/Packages"
stanza check "$stage/Packages"
# Check the expected package count, then make and sign Release.
```

Check each final index, including `stanza check Packages.gz` and
`stanza check Packages.xz` (system gzip and xz). For plain input use
`producer | stanza check -` with pipefail. Success is silent. Exit 1
means bad content, 2 means usage, input or tool failure. Stop on either.

- [aptly](https://www.aptly.info/doc/aptly/publish/snapshot/) can export
  with `aptly publish snapshot -skip-signing "$snapshot" "$prefix"`
  in a private staging repository.
- [reprepro](https://manpages.debian.org/trixie/reprepro/reprepro.1.en.html)
  can run `reprepro -b "$stage" export "$suite"` without SignWith in
  the staging distribution.

Keep staging offline. Check every component and architecture, sign the
staged Release externally and promote those same files without rebuilding.

## Guarantees

Lintian::Deb822 already catches missing colons. Use it if that is enough.
stanza also rejects repeated names regardless of case, missing index
fields, bad counts or digest shapes and conflicting copies of a package
version for one architecture. Empty indexes are valid. Check the .deb
separately for omitted dependencies. [Limits](docs/guarantees.md) |
[Reader comparison](docs/comparison.md) | [Build and API](docs/reader.md) | [Staging example](tests/publish.sh)
