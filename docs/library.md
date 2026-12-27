# The library

In a checked `.rt` function, slicing directly needs a bounds proof. The [mirror check](first-use.md) uses `get` instead.

`read` takes an index as bytes. It gives one number for each byte, its role, or says where the file is broken. `field` finds the
fields by role. See [the grammar](../specs/grammar.md).

[examples/depends](../examples/depends/src/main.rt) prints each package with its `Depends` in either field order.

<!-- example: examples/depends/src/main.rt 8-39 -->
```rust
/// Each package with its `Depends`, in the order of the index.
fn needs(index: &[u8]) -> Result<Vec<(String, String)>, String> {
    let roles = match aptlint::read(index) {
        Ok(roles) => roles,
        Err(refusal) => return Err(format!("line {} is broken", aptlint::line(index, refusal.at))),
    };
    let mut found = Vec::new();
    let mut at = 0;
    while at < index.len() {
        let start = at;
        let mut package = String::new();
        let mut depends = None;
        while let Some(field) = aptlint::field(&roles[at..]) {
            let name = &index[at..at + field.name];
            let value = index[at + field.name + 1..at + field.whole].trim_ascii();
            if name.eq_ignore_ascii_case(b"Package") {
                package = String::from_utf8_lossy(value).to_string();
            } else if name.eq_ignore_ascii_case(b"Depends") {
                depends = Some(String::from_utf8_lossy(value).to_string());
            }
            at += field.whole;
        }
        if let Some(value) = depends {
            if package.is_empty() {
                return Err(format!("line {} has Depends but no Package", aptlint::line(index, start)));
            }
            found.push((package, value));
        }
        if at < index.len() { at += 1; }
    }
    Ok(found)
}
```

| Role | The byte is |
|---|---|
| 0 | an empty line |
| 1, 2 | the first byte of a name, and any other of it |
| 3 | the colon, or a blank between it and the value |
| 4 | in the value, with the blanks inside it and behind it |
| 5 | the line feed at the end of a line that isn't empty |
| 6 | a blank that a continued line begins with |

- **`read(bytes)`** gives `Err(Refusal { at, fault })` for a file outside the grammar. `at` is the byte where the fault shows. For a
  field that stands twice this is the colon of the second one. The first fault counts.
- **`read_in(bytes, buffer)`** clears the supplied byte vector and uses it for the roles. The result is the same as for `read`.
  To check for space first, call `try_reserve_exact(bytes.len())` on an empty vector. Duplicate checks still need separate space.
- **`line(bytes, at)`** is the number of the line that has this byte, from 1.
- **`field(roles)`** gives the lengths of the name and of the whole field that begins where the slice does, or `None`. Give it
  roles from `read`, and only from the same bytes.
- **The value** is `bytes[at + name + 1..at + whole]`. It has the blanks behind the colon, the line feeds and the indentation as they
  are in the file.

Roles cost one byte per input byte. Duplicate checks copy the current record's field names.
The hash table uses a fixed seed, so a crafted file can slow `read`.

## What is proved

The contracts stand above the functions in [src/lib.rt](../src/lib.rt), and the definitions in [specs/Lib.antt](../specs/Lib.antt).

- `read` gives `Ok(roles)` exactly if `Reading bytes roles` holds (clauses `good` and `taken`). `Reading` has three parts: `Lines`,
  which goes over the bytes one by one and allows a role only after the role before it, UTF-8, and `repeat_at`, which finds no name
  twice.
- There is at most one such list of roles (`unique` in [proofs/Reading.antt](../proofs/Reading.antt)). It has one role for each byte
  (`coverage`), and each byte that isn't an empty line belongs to a field (`owned`).
- A refusal names the first fault (clause `stop`, and `first_stop`), where the three parts are compared by their place in the file.

`Lines` is written like the program that checks it, with the same classes of bytes. So a wrong class would be in both. Therefore
[tests/model.py](../tests/model.py) has the rules once more, in Python and by whole lines, and compares 89,604 small files: each
role, each line of a refusal and each reason.

## Using it

You need what [CONTRIBUTING.md](../CONTRIBUTING.md#setting-up) lists. Copy `.bazelversion` and `.bazelrc` from the root of
the source checkout, or create them as in [the first example](first-use.md). Add this to your `MODULE.bazel`:

```starlark
bazel_dep(name = "aptlint")
git_override(
    module_name = "aptlint",
    remote = "https://github.com/BackendCat/aptlint.git",
    tag = "v0.3.1",
)

# The root module supplies the override for aptlint's CLI dependency too.
bazel_dep(name = "passhash")
git_override(
    module_name = "passhash",
    remote = "https://github.com/BackendCat/passhash.git",
    commit = "6b1ea952a0d8c188460449b521560f891eab5dfa",
)

bazel_dep(name = "rattle")
local_path_override(
    module_name = "rattle",
    path = "/path/to/rattle/rattle",  # the rattle/ folder in the checkout
)
```

Then put `"@aptlint//:aptlint"` in your `deps`. Before 1.0, a new minor version may change the interface.
