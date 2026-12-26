# Contributing

## Before a change

- **A wrong alarm is the worst fault.** Who is stopped for nothing takes the check out of the script. A new rule needs a case in
  [tests/cases.py](tests/cases.py) that shows what APT or another program that people use does with it, and no repository in use may break it.
- Open an issue first for a change of a promise: a clause in `src/lib.rt` or a definition in `specs/`. A weaker clause breaks the proofs
  of others. The meaning of a status never changes.
- If a rule refuses an index that APT is content with, say which one. That it is against Policy isn't reason enough to keep the rule.

## Setting up

You need x86-64 Linux with AVX2, [Bazelisk](https://bazel.build/install/bazelisk) as `bazel`, Python 3.10 or later, and `gzip` and `xz` for the
tests. [Rattle](https://github.com/anthropics/rattle) has to be in `.cache/upstream`, at commit
`3237c1496bb7566637d2bacf51c67d8c984d4e56` and with its compiler in `rattle/build/rattle`.
[rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt#on-your-computer) says how to unpack one that is already built.

## Checks

```sh
bazel build //...                                            # with all proofs
python3 -B tests/program.py                                  # the program: indexes, folders, gzip and xz
python3 -B tests/model.py bazel-bin/tests/reader/reader      # the library against a second reader in Python
tests/refused/run.sh                                         # plants bugs, which the proofs or the tests have to find
python3 -B tests/readme.py                                   # the script and the output in README.md; needs apt-ftparchive
```

These need a container, and aren't part of each change:

- `tests/apt.py` asks APT itself about each fault. It starts Docker.
- `tests/tools.py` gives broken packages to dpkg-scanpackages, aptly, reprepro and apt-ftparchive, and `tests/publish.sh` a good one.
- `tests/compare.py` and `tests/compare.rs` ask other readers.
- `tests/speed.py` measures.

If one of the first two shows something new, change the tables in [docs/faults.md](docs/faults.md).

## A release

The version is in `MODULE.bazel`, `cli/src/main.rt` and the README. A tag `v*` starts `.github/workflows/release.yml`, which makes the
archive and a draft. `tools/release.sh VERSION` makes the same archive and publishes nothing.

## Rules

- A new function in `src/` gets its `ensures`. No `partial`, no `unproved`, no `axiom`, no hole.
- A new planted bug is a patch in `tests/refused/proofs/` or `tests/refused/tests/`.
- A new promise gets a row in [docs/guarantees.md](docs/guarantees.md). A row gets weaker only with a line in the changelog.
- Messages say what is wrong, what it does and what to repair, for somebody who doesn't know the format.
- Comments say why, not what. Text is plain ASCII, except for AnTT's own symbols.
