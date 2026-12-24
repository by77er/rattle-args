# rattle-derive-args

A command-line argument parser for [Rattle](https://github.com/anthropics/rattle), with proofs. You describe the options as a
struct and the subcommands as an enum, much as with Rust's `clap`.

This is a research project. It is unofficial, isn't affiliated with Anthropic, and isn't meant for production.

**Documentation:** [`args`](https://by77er.github.io/rattle-doc/rattle_args/0.1.0/args/), made by [rattle-doc](https://github.com/by77er/rattle-doc): each item's contract and whether it is proved.

```rust
use args::{Args, Commands};
use std::path::PathBuf;

#[derive(Drop, Args)]
/// Keeps a list of tasks.
#[command(version = "0.1")]
pub struct Options {
    /// The file with the tasks
    #[arg(short, default = "tasks.txt")]
    pub file: PathBuf,

    #[arg(subcommand)]
    pub command: Command,
}

#[derive(Drop, Commands)]
pub enum Command {
    /// Add a task
    Add(Add),
    /// Show all tasks
    List,
}

#[derive(Drop, Args)]
pub struct Add {
    /// How soon, from 0 to 255
    #[arg(short, default = "10")]
    pub priority: u8,

    /// What to do
    #[arg(positional)]
    pub text: String,
}

#[unconfined]
fn main() {
    let options: Options = args::parse();
    // ...
}
```

```
$ tasks lst
error: there is no subcommand 'lst'; did you mean 'list'?

  tasks lst
        ^^^

Usage: tasks [OPTIONS] <COMMAND>
For more, try '--help'.
```

A program needs no proofs of its own, only `const_eval = True` in its Bazel rule. The examples are [`copy`](examples/copy/src/main.rt)
with plain options, [`tasks`](examples/tasks/src/main.rt) with subcommands, and [`again`](examples/again/src/lib.rt), which has the
round trip proved for its own struct.

## Describing options

| Field | Option |
|---|---|
| `bool` | A flag. |
| `T` | A value that has to be given, unless it has a default. |
| `Option<T>` | A value that may be left out. |
| `Vec<T>` | Any number of values, in order. |
| `NonEmpty<T>` | One or more values, in order. Help shows it as needed, as in `<FILE>...`. |

`T` is `String`, `OsString`, `PathBuf`, an integer type up to 64 bits, or a type of yours with `impl Value`. An `OsString` or a
`PathBuf` takes any bytes, and a `String` only UTF-8.

`#[arg(..)]` takes `short`, `short = 'j'`, `long = "jobs"`, `default = "4"`, `value_name = "N"`, `positional` and `subcommand`.
`#[command(..)]` takes `version` and `about` on a struct, and `name` on a variant. Doc comments are the help. A derive can't see
what is above itself, so a struct's own doc comment goes below its `#[derive(..)]`, or into `about`.

## Errors of the program's own

A mistake that only the program can see, such as two values that don't go together, can be reported in the same way:

```rust
args::fail::<Options>("there's no task 0; the first is 1, and the last is -1");
```

That writes `error: ` and the text, then the usage of the subcommand that the arguments lead to, and exits with 2.
`args::error_message` gives the same text without printing it or exiting.

## Reading arguments

`--name value`, `--name=value`, `-n value`, `-nvalue`, `-n=value` and `-abc` all work. After `--`, everything is positional.
These rules are easy to miss:

- A value that starts with `-` has to be attached, as in `--number=-3`. A lone `-` is an ordinary value.
- A flag or a single value that is given twice is an error.
- `--help` and `--version` end the reading at once, so what comes after them isn't looked at. An error before them comes first.
- A struct has either positional arguments or subcommands. The first bare word is the subcommand, and it gets all that follows.
- Only the last positional argument can be an `Option`, a `Vec` or a `NonEmpty`.

## Building

It needs a checkout of Rattle at commit `3237c1496` of `anthropics/rattle`, built as its README says, at `../ext/rattle/rattle`
beside this folder. Another place can be given with `--override_module=rattle=/path/to/rattle/rattle`.

```
bazel build //...          # the library, its proofs, the examples and the program for the comparison
tests/all.sh               # the proofs, the examples' messages, and random command lines against clap
tests/mutations.py         # broken versions that the proofs and the compiler have to refuse
```

There are no Bazel test targets, so `bazel test //...` has nothing to run; the tests are the scripts above. The comparison in
`tests/compare` builds its `clap` side with Cargo, which fetches `clap` from crates.io.

## What is proved

[`specs/Lines.antt`](args/specs/Lines.antt) has the grammar as a short list of rules. [`src/scan.rt`](args/src/scan.rt) states the
theorems about it, and [`src/shape.rt`](args/src/shape.rt) the round trip.

| Claim | |
|---|---|
| Reading arguments never panics and always ends, whatever they are. So does writing the messages. | Proved, but a type's own `impl Value` answers for itself. `parse` does IO and exits, so it is only proved not to panic |
| The reader accepts exactly the grammar's command lines, and gives what the grammar says. | Proved |
| `error_message` starts with `error: ` and the program's text, and never panics. | Proved. That the usage is the subcommand's is tested |
| Which error comes for any other line. | Proved equal to [`specs/Grammar.antt`](args/specs/Grammar.antt), a function that reads the line from left to right |
| Each argument gives a value or a flag, names the option that the next one is for, is the `--`, or belongs to the subcommand. Otherwise there is an error. | Proved, up to a `--help` or `--version` |
| No value goes to an option that isn't in the table, and each field gets all that was given for it or reports an error. | Proved |
| An error points at an argument that is there. | Proved |
| Options written as arguments and read again are the same. | Proved for any struct whose derived functions are what they should be. See below |
| Two options with one name, or any other description that makes no sense, stop the compiler. | Proved for the check. That the derives run it is tested |
| A table that makes no sense is an error before any argument is read. | Proved. It is for tables written by hand |
| `parse()` leaves out only the first argument, the program's name. | Proved for the function that collects them, not for `parse` as a whole |
| The derives turn the struct into the right table and back. | Tested, and proved in `examples/again` for its own structs |
| The words and the layout of help and errors. | Tested |

**The round trip has a condition.** A derive in Rattle can't write contracts. So the theorem for a derived struct asks what its two
derived functions do, which are the ones that take it apart and put it together. A program that wants the theorem says so in
`specs/Impls.antt`, and the compiler then checks it against the derived code. `examples/again` does this in about 60 lines. Without
them everything else in the table still holds. A type with its own `impl Value` also has to state and prove that it reads what it writes.

`tests/all.sh` checks the proofs, the messages of the examples, and 200,000 random command lines against `clap`. The two agree on
which lines are right and on what those mean, with two exceptions: `clap` refuses an empty path, and reads `-0` as an unsigned number.
If a line has several mistakes,
the two may report different ones. `tests/mutations.py` breaks the code in 37 ways and checks that a proof refuses each one, and
breaks a program's options in 16 ways that the compiler has to refuse.

## What isn't here

- Struct variants in an enum of subcommands. Give the variant a struct of its own.
- Counted flags like `-vvv`, options that exclude or need each other, and options that a subcommand shares with its parent.
- Abbreviated names, aliases, and `--no-name` for a flag.
- More than about 60 options in one struct, since Rattle limits the size of a constant.
- Colors, shell completion, environment variables and config files.

The compiler doesn't show the text of a panic in a constant. It does show the function that it was in, so a refused program has an
error such as "called from `args::check::two_options_have_the_same_long_name`".

## Versioning

Releases follow [semantic versioning](https://semver.org): the version is in `MODULE.bazel`, and each release has a tag
`vX.Y.Z` and a GitHub release. While the version is 0.x, a minor release (0.1 → 0.2) may break what uses it, and a patch
release (0.1.0 → 0.1.1) only fixes. The public API is the public items of `@derive_args//args` (with its derives and the
attributes they take), the contracts on those items, and the labels of those targets. A contract that asks more of its
caller, or promises less, is a breaking change. Examples, tests and tools may change in any release.

Version 0.2.0 renames the Bazel module from `rattle_args` to `derive_args`, since another author's parser already has the old
name. To update, change the name in your `bazel_dep` and your override, and `@rattle_args//args` to `@derive_args//args`. The
crate is still `args`, so no source file changes. The repository is now `rattle-derive-args`, and GitHub sends the old address on.

## Licence

Apache-2.0, like Rattle. See [LICENSE](LICENSE). Nothing here is copied from `clap`, which is used only in `tests/compare`.
