"""One good record, and changes of it. The first is the fault of Debian bug 1149125."""
BASE = (b"Package: example\nVersion: 1.0\nArchitecture: amd64\n"
        b"Maintainer: Example <example@example.org>\n"
        b"Description: sample\nDepends: needed\nFilename: pool/example.deb\n"
        b"Size: 17\nSHA256: " + b"a" * 64 + b"\n\n")


def before_depends(line):
    return BASE.replace(b"Depends:", line + b"\nDepends:")


# What stands in the place of `needed`. APT can't read an index with one of the first, or only its version 3.0 and later can.
BAD_RELATIONS = [
    b"needed,, other", b", needed", b"needed, , other", b"needed || other", b"| needed", b"needed other", b"needed >= 1.0",
    b"needed (>= )", b"needed (>=)", b"needed ()", b"needed (>= 1.0", b"needed >= 1.0)", b"(>= 1.0)", b"needed (>= 1.0) other",
    b"needed (>= 1.0) (<< 2.0)", b"needed (!= ), other", b"needed [amd64]", b"needed <!nocheck>", b"needed\n other", b"needed (=1)",
]
# APT reads these, and installs the package without one of the two, or crashes at a `|` in the end.
LOST_RELATIONS = [b"needed |", b"other, needed | ", b"needed (>= 0.5, other (>= 1.0)", b"needed (>= 0.5 | other)", b"needed (>= 0.5,, other)"]
GOOD_RELATIONS = [
    b"needed (>= 1.0)", b"needed(<<2:1.0-1~rc1),other", b"needed | other", b"needed:any (>= 1.0) | other:amd64, more", b"needed,",
    b"needed , other ,", b"needed,\n other (>=\n 1.0)", b"\n needed", b"needed (> 1.0)", b"needed (1.0)", b"needed (== 1.0)",
    b"needed (=12)", b"needed (=1), other", b"needed (>= ${version})", b"needed (>= 1.0 beta)", b"needed, Other_One, a/b;c",
]


def with_relations(value):
    return BASE.replace(b"needed", value)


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
    yield "NUL in value", before_depends(b"Extra: x\x00y"), 6
    yield "CRLF", BASE.replace(b"\n", b"\r\n"), 1
    yield "broken UTF-8", before_depends(b"Extra: \xff"), 6
    yield "folded Version", BASE.replace(b"Version: 1.0", b"Version:\n 1.0"), 2
    yield "missing Architecture", BASE.replace(b"Architecture: amd64\n", b""), 1
    yield "negative Size", BASE.replace(b"Size: 17", b"Size: -1"), 8
    yield "short SHA256", BASE.replace(b"a" * 64, b"a" * 63), 9
    yield "empty Provides", before_depends(b"Provides:"), 6
    for value in BAD_RELATIONS + LOST_RELATIONS:
        yield f"Depends: {value.decode()!r}", with_relations(value), 6


def more():
    """Further changes, to see what APT makes of them. aptlint takes some and refuses others."""
    yield "untouched", BASE
    yield "Package not first", BASE.replace(b"Package: example\nVersion: 1.0\n", b"Version: 1.0\nPackage: example\n")
    yield "empty Section", before_depends(b"Section:")
    yield "empty Priority", before_depends(b"Priority: ")
    yield "empty Depends", BASE.replace(b"Depends: needed", b"Depends:")
    yield "missing Package", BASE + BASE.replace(b"Package: example\n", b"")
    yield "missing Version", BASE.replace(b"Version: 1.0\n", b"")
    yield "missing Filename", BASE.replace(b"Filename: pool/example.deb\n", b"")
    yield "missing Size", BASE.replace(b"Size: 17\n", b"")
    yield "missing SHA256", BASE.replace(b"SHA256: " + b"a" * 64 + b"\n", b"")
    yield "only MD5sum", BASE.replace(b"SHA256: " + b"a" * 64, b"MD5sum: " + b"b" * 32)
    yield "Size with leading zero", BASE.replace(b"Size: 17", b"Size: 017")
    yield "Size with unit", BASE.replace(b"Size: 17", b"Size: 17 B")
    yield "Installed-Size with unit", before_depends(b"Installed-Size: 12 kB")
    yield "Installed-Size with fraction", before_depends(b"Installed-Size: 12.5")
    yield "upper-case SHA256", BASE.replace(b"a" * 64, b"A" * 64)
    yield "short MD5sum beside SHA256", before_depends(b"MD5sum: abc")
    yield "short Description-md5", before_depends(b"Description-md5: abc")
    yield "folded Architecture", BASE.replace(b"Architecture: amd64", b"Architecture:\n amd64")
    yield "Architecture with two words", BASE.replace(b"Architecture: amd64", b"Architecture: amd64 i386")
    yield "Version with a space", BASE.replace(b"Version: 1.0", b"Version: 1.0 beta")
    yield "Filename with a space", BASE.replace(b"pool/example.deb", b"pool/example 1.deb")
    yield "capital letter in Package", BASE.replace(b"Package: example", b"Package: Example")
    for value in GOOD_RELATIONS:
        yield f"Depends: {value.decode()!r}", with_relations(value)
    yield "same version, other Depends", BASE + BASE.replace(b"needed", b"other")
