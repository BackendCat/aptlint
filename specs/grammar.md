# The form of an index

This is what [Lib.antt](Lib.antt) says in AnTT, and what the library accepts: no more and no less. It is
[Debian Policy 5.1](https://www.debian.org/doc/debian-policy/ch-controlfields.html#syntax-of-control-files) as it applies to a
`Packages` file, with the differences below.

    index         = empty* (record (empty+ record)* empty*)?
    record        = field+
    field         = header continuation*
    header        = name ":" text
    continuation  = (space | tab) text

- **Lines.** Each `header`, `continuation` and `empty` is one line and owns the line feed at its end. The last line may lack it. An
  `empty` has nothing else. Only the byte 10 ends a line.
- **Names.** One or more of the bytes 33 to 57 and 59 to 126, not beginning with `#` or `-`. The first colon ends the name. No two
  fields of a record have the same name, where A to Z count as a to z.
- **Text.** Any UTF-8 without the bytes 0 to 8, 10 to 31 and 127. So a carriage return is refused.
- **A continuation** has something in it besides spaces and tabs.

Where a field ends follows from this: in front of the next line that is empty or begins with a name. A colon in a continued line is text.

## Where this differs from Policy 5.1

| | Policy | Here | Why |
|---|---|---|---|
| A field without a value | not in binary packages | accepted | HashiCorp, Grafana, GitHub CLI and others publish an empty `Section`. APT reads it. |
| Fields that have to stand on one line | by the name of the field | any field may go on | The library doesn't know fields. The program checks the few that matter. |
| Comments | only in `debian/control` | refused | The same. |

## What the program checks besides

This is tested, not proved. [What happens otherwise](../docs/faults.md) says for each rule what APT and others do.

- `Package`, `Version` and `Architecture` are there and are one word each. `Filename` is there, on one line.
- `Size` is there, in digits, above 0 and below 2^64.
- `SHA256` or `SHA512` is there. These two, `SHA1`, `MD5sum` and `Description-md5` have 64, 128, 40, 32 and 32 digits, with small
  letters. If one of them is there and empty, it counts as missing.
- `Depends`, `Pre-Depends`, `Recommends`, `Suggests`, `Enhances`, `Conflicts`, `Breaks`, `Replaces` and `Provides` have names, each
  with one `(OPERATOR VERSION)` behind it or none, and with `,` or `|` between them. A `,` may stand at the end, a `|` may not. This is
  what APT reads, and more than Policy allows. A version has none of `(`, `,` and `|`. `Provides` isn't empty.
- Records of one index with the same `Package`, `Version` and `Architecture` have the same fields with the same values. Their order,
  the case of names and the blanks around a value don't count.
- `Packages`, `Packages.gz` and `Packages.xz` of one folder have the same content.
- There is a package in at least one of the indexes that one call checks.
