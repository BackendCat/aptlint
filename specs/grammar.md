# What one reading means

Input is a binary Packages index, after decompression. Use UTF-8 and LF.
Keep byte offsets, starting at zero. Line numbers start at one. The last
line may lack LF. Empty input is an empty index. An empty physical line
is a separator. Leading, trailing and repeated separators are harmless.

    file          = separator* (stanza (separator+ stanza)* separator*)?
    stanza        = field+
    field         = header continuation*
    header        = name ":" text
    continuation  = (SP | TAB) text

Here each header and continuation is a whole physical line. A separator
is one LF. Each non-separator line owns its ending LF if present.
A name has one or more ASCII bytes 33..57 or 59..126. The first cannot
be '#' or '-'. Compare names with ASCII A..Z mapped to a..z. No name
occurs twice in one stanza. Text excludes LF, DEL and C0 except TAB.
Each continuation and each field as a whole needs a non-space, non-tab
value byte. An empty header value therefore needs a continuation.
A blank description paragraph is written as an indented dot.

A field starts at column one. The first colon on that line closes its
name. A colon on an indented line is always data. Preserve the entire raw
value between the colon and the last line ending, including indentation.
The next header, separator or EOF ends the field. No source comments,
CRLF conversion, trimming of lines or error recovery. This is a strict
boundary profile of [Policy 5.1](https://www.debian.org/doc/debian-policy/ch-controlfields.html#syntax-of-control-files).
It leaves interpretation of simple, folded and multiline values to the
consumer. Unknown fields can have continuations.

## Claims to check

For every finite byte string the reader accepts exactly the files above.
On success it gives the unique ordered reading. Each position has one
role, belonging to one field or to a separator. Taking bytes back in
role order recovers the input exactly. No gap, overlap or second reading.
A field owns all positions from its first name byte up to the next
first name byte or separator, exclusively. Absence means no such header.
A rejected file identifies the first offending line and the rule it
broke. For a pending empty field, blame its header when the next line
or EOF rules out a continuation. For duplicates blame the later header.
These claims concern the library. The command also checks record contents.

## Packages checks

[RepositoryFormat, Packages](https://wiki.debian.org/DebianRepository/Format#Packages)
requires Package first, Filename, positive decimal Size without leading
zeroes, and SHA256 or SHA512. Check those digests, SHA1 and MD5sum when
present for 64, 128, 40 and 32 lower-case hex digits respectively.
If present, Description-md5 needs 32 lower-case hex digits for the
[translation lookup](https://wiki.debian.org/DebianRepository/Format#Description-md5).
[Policy 5.3](https://www.debian.org/doc/debian-policy/ch-controlfields.html#binary-package-control-files-debian-control)
requires Version and Architecture. Use these with Package as a literal
identity. These scalar fields must fit on one line. Installed-Size, if
present, counts KiB (Policy 5.6.20). Check unsigned decimal values within
64 bits. Compare records sharing an identity within one index, including
dependencies and other metadata. Report differing field maps, ignoring
field order, name case and outer horizontal space. This is a local
publication rule motivated by RepositoryFormat's metadata agreement
requirement and [Debian #1149125](https://bugs.debian.org/1149125#10).
No version ordering or inference of omitted .deb fields.
