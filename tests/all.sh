#!/bin/bash
# Checks every proof, and then what the programs do. Cargo builds the program to compare with, which uses clap.
# tests/mutations.py is apart, since it takes a few minutes.
set -e
cd "$(dirname "$0")/.."
nice bazel build //args //examples/... //tests/...
tests/messages.py
nice cargo build --quiet --release --manifest-path tests/compare/clap/Cargo.toml
tests/compare/compare.py bazel-bin/tests/compare/reader/reader tests/compare/clap/target/release/reader-with-clap "${1:-200000}" "${2:-1}"
