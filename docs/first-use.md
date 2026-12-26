# Check a mirror index before copying it

This caller uses the public aptlint tag `v0.3.1`. This mirror also wants Package first. After a successful parse, field reports byte lengths relative to the supplied slice of roles. Use get on the original bytes so the checked caller need not supply a proof for direct indexing. Keep the parse error and its byte offset if the operator needs a diagnostic.

Start in an empty directory on x86-64 Linux with AVX2. Use Bash, Git, GCC, Python 3, curl,
GNU tar, zstd, sha256sum and Bazelisk installed as `bazel`. The compiler
archive is the unofficial Rattle build used in CI. The root module supplies
all overrides, including those needed by dependencies.

```bash
set -euo pipefail
mkdir -p .cache/upstream src proofs
curl -fsSL https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/rattle-3237c1496-linux-x86_64.tar.zst -o .cache/compiler.tar.zst
echo 'b731d6d0c3fdf9127c165cf757b36b632e22212b0be28afb4628922cb0bb698f  .cache/compiler.tar.zst' | sha256sum -c -
tar --zstd -xf .cache/compiler.tar.zst -C .cache/upstream
echo .cache > .bazelignore
cat > .bazelversion <<'END'
9.3.1
END
cat > .bazelrc <<'END'
build --incompatible_strict_action_env
build --sandbox_default_allow_network=false
build --keep_going
# This takes your options for Rattle's folder.
try-import %workspace%/.cache/upstream/rattle/user.bazelrc
END
cat > MODULE.bazel <<'END'
module(name = "useaptlint")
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
    path = ".cache/upstream/rattle",
)
END
cat > BUILD.bazel <<'END'
load("@rattle//bazel:rules.bzl", "rattle_binary")

rattle_binary(
    name = "check",
    deps = ["@aptlint//:aptlint", "@rattle//library/std"],
)
END
cat > src/main.rt <<'END'
#![targets("x86_64-linux")]

// This mirror requires Package to be the first field.
fn starts_with_package(index: &[u8]) -> bool {
    let Ok(roles) = aptlint::read(index) else { return false; };
    let Some(field) = aptlint::field(&roles) else { return false; };
    index.get(..field.name).is_some_and(|name| name.eq_ignore_ascii_case(b"Package"))
}

#[unconfined]
fn main() -> u8 {
    if !starts_with_package(b"Package: tea\nVersion: 1\n") || starts_with_package(b"Package: tea\npackage: coffee\n") { return 1; }
    println!("reject duplicate package field");
    0
}
END
cat > proofs/Lib.antt <<'END'
from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where
pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic
END
bazel build //:check
"$PWD/bazel-bin/check"
```

Expect `reject duplicate package field` and exit status 0. A nonzero exit means a check or
setup step failed.
