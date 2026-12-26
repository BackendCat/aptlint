# Changelog

## 0.1.1 - 2026-12-26

The archive includes the README, its documents and a Packages file with one missing space. Nothing in the program changed.

## 0.1.0 - 2026-12-26

The first version. [docs/guarantees.md](docs/guarantees.md) lists what it promises, and what holds each promise.

- `aptlint` checks each `Packages`, `Packages.gz` and `Packages.xz` of a repository, given as a folder, as files or through a pipe.
  Its status is 0 if all can be published, 1 if something is wrong, and 2 if something could not be read.
- The library has `read`, `field` and `line` for the form of an index, with proofs.
