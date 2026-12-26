"""One reconstruction of #1149125 and twenty independent changes."""
BASE = (b"Package: example\nVersion: 1.0\nArchitecture: amd64\n"
        b"Maintainer: Example <example@example.org>\n"
        b"Description: sample\nDepends: needed\nFilename: pool/example.deb\n"
        b"Size: 17\nSHA256: " + b"a" * 64 + b"\n\n")


def before_depends(line):
    return BASE.replace(b"Depends:", line + b"\nDepends:")


def cases():
    yield "#1149125 unindented prose", before_depends(b"unindented text"), 6
    yield "orphan continuation", b" orphan\n" + BASE, 1
    yield "orphan tab after separator", BASE + b"\tmore\n", 11
    yield "space-only line", before_depends(b" "), 6
    yield "tab-only line", before_depends(b"\t"), 6
    yield "comment", before_depends(b"# comment"), 6
    yield "leading hyphen", before_depends(b"-Bad: x"), 6
    yield "empty name", before_depends(b": x"), 6
    yield "space before colon", before_depends(b"Field : x"), 6
    yield "internal tab in name", before_depends(b"Bad\tName: x"), 6
    yield "non-ASCII name", before_depends(b"Caf\xc3\xa9: x"), 6
    yield "duplicate Depends", before_depends(b"Depends: other"), 7
    yield "case variant", before_depends(b"dEpEnDs: other"), 7
    yield "empty field", before_depends(b"Empty: \t"), 6
    yield "NUL in value", before_depends(b"Extra: x\x00y"), 6
    yield "CRLF", BASE.replace(b"\n", b"\r\n"), 1
    yield "broken UTF-8", before_depends(b"Extra: \xff"), 6
    yield "folded Version", BASE.replace(b"Version: 1.0", b"Version:\n 1.0"), 2
    yield "missing Architecture", BASE.replace(b"Architecture: amd64\n", b""), 1
    yield "negative Size", BASE.replace(b"Size: 17", b"Size: -1"), 8
    yield "short SHA256", BASE.replace(b"a" * 64, b"a" * 63), 9
