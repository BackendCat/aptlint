# Build and read an index

The local target is x86_64 Linux. With the Rattle toolchain configured,
point `.cache/rattle` at its Rattle module. Build `//cli:check` and
`//tests/reader:reader` in a proved build. The Bash script `./stanza`
looks for `bazel-bin/cli/check`, then `.cache/check` for a binary copied
from a builder. Keep the executable and script from the same revision.
Put the checkout on PATH or symlink the launcher. The optional decoders
must be on PATH. Use Python 3.10 or later for the tests.

```sh
python3 -B tests/check.py
python3 -B tests/model.py bazel-bin/tests/reader/reader
python3 -B tests/bench.py bazel-bin/tests/reader/reader
python3 -B tests/bench.py bazel-bin/cli/check
```

## Library

Depend on `//:stanza`. Use the same input and returned roles throughout.
[The grammar](../specs/grammar.md) defines what the reader accepts.
The library leaves binary package checks to the program.

```rust
let (roles, at, reason) = stanza::read(bytes);
if reason != 0 {
    let line = stanza::line(bytes, at, reason);
    eprintln!("line {}, error {}", line, reason);
    return;
}
let mut i = 0;
while i < roles.len() {
    if roles[i] == 0 {
        i += 1;
        continue;
    }
    let (colon, width) = stanza::span(&roles[i..]);
    let name = &bytes[i..i + colon];
    let raw = &bytes[i + colon + 1..i + width];
    // raw includes the last LF if one was present.
    i += width;
}
```

On success `at` is the byte length. An empty line separates stanzas.
A field starts at role 1 and runs up to the next 0, 1 or EOF. Each
byte of UTF-8 has a role. No Unicode normalization takes place.

| Role | Byte belongs to |
|---|---|
| 0 | separator LF |
| 1, 2 | first and later name bytes |
| 3 | colon or leading header padding |
| 4 | value, including any trailing spaces |
| 5, 6 | line LF after content or after a still empty header |
| 7 | continuation indentation |

On failure discard the trace. Offsets start at zero. The earliest
boundary error, second colon for a repeated name, or invalid UTF-8
sequence wins. A boundary or name error wins a tie with encoding.

| Reason | Where the reader stops |
|---|---|
| 8 | Indentation with no prior field |
| 9 | Non-continuation or EOF after an empty field. Blame the header |
| 10 | Illegal first name byte |
| 11 | Illegal later name byte or missing colon at LF or EOF |
| 12 | LF or EOF after indentation alone |
| 13 | Forbidden control byte in a value |
| 14 | Colon of the second spelling in this stanza |
| 15 | First byte of the invalid sequence |

## Reading the proof

[Lines](../specs/Lib.antt) pairs one byte with one role per step.
The previous role determines whether this byte starts a line, continues
a name or belongs to a value. Reading adds UTF-8 and a fresh set of
case-folded names at every separator. These are the formal definitions
to compare with the prose. The grammar and the algorithm share the
single-byte classification rules.

In [Reading.antt](../proofs/Reading.antt), sound and complete connect
lines with the boundary scan. accepted and taken connect Reading with
the total reader's Verdict in both directions. unique equates any two
readings. coverage pairs every byte once and recovers the input. owned
rules out an orphan role. Walking back from an interior byte must reach
a field start before any separator. first_stop characterizes the legal
prefix and the next byte or EOF. The separate repeat_at and UTF-8
checks in Verdict can give an earlier offset. The independent
[physical line tests](../tests/model.py) compare complete traces and
first refusal lines.

## Rehearse publication

In a disposable trixie container with dpkg-dev, apt-utils, aptly,
reprepro, gpg, gzip, xz-utils and stanza on PATH, run
`bash tests/publish.sh`. It uses a temporary home, an invented .deb and
private unsigned staging. The example exercises generation and checks,
including the separate export after reprepro --export=never.
It leaves its temporary tree for inspection until container removal.
