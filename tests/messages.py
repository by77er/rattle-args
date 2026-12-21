#!/usr/bin/env python3
"""Runs the examples, and checks what they write and how they end against messages.txt.

Run it from the repository's root after building the examples. With --write it writes messages.txt instead.
"""

import pathlib
import subprocess
import sys

LINES = [
    "copy --help", "copy -h --nonsense", "copy --version", "copy -V", "copy out", "copy -vj 8 --skip .o -s .a out a b",
    "copy -vnj8 --log=/tmp/log --existing=skip -- out -a --b", "copy", "copy -j", "copy --jobs", "copy --jobs --verbose out",
    "copy --job=4 out", "copy --jbos=4 out", "copy --hlep", "copy -j many out", "copy -j 4294967296 out", "copy -vx out",
    "copy --verbose=yes out", "copy -v out -v", "copy --existing=maybe out", "copy --existing maybe", "copy -\udcff out",
    "copy --\udcff out", "copy --skip \udcff out", "copy \udcff \udcfe -v", "copy \x1b[31m --\x1b[31m",
    "tasks", "tasks --help", "tasks -V", "tasks add --help", "tasks list --help", "tasks list --version", "tasks add hello",
    "tasks -f x done -n=-3", "tasks -f x done -n -3", "tasks lst", "tasks help", "tasks -- list", "tasks list extra",
    "tasks done", "tasks add -p 1 -p 2 x", "tasks add -p 256 x", "tasks add", "tasks add one two", "tasks --file add",
    "tasks label --help", "tasks label -n 2", "tasks label -n 2 a b", "tasks label -n two a", "tasks done -n 0",
    "tasks label -n 0 -- -x --y", "tasks -f x done -n=0", "copy -j x out",
]


def main():
    root = pathlib.Path(__file__).resolve().parent
    text = ""
    for line in LINES:
        program, *args = [word.encode("utf-8", "surrogateescape") for word in line.split(" ")]
        path = root.parent / "bazel-bin/examples" / program.decode() / program.decode()
        done = subprocess.run([str(path).encode(), *args], capture_output=True, check=False)
        shown = line.encode("utf-8", "backslashreplace").decode().replace("\x1b", "\\x1b")
        text += f"$ {shown}\n{done.stdout.decode()}{done.stderr.decode()}[{done.returncode}]\n\n"
        assert not (done.stdout and done.stderr), line
    file = root / "messages.txt"
    if "--write" in sys.argv:
        file.write_text(text)
    elif file.read_text() != text:
        sys.exit("these messages aren't those of tests/messages.txt; look at `tests/messages.py --write` and `git diff`")
    print(f"{len(LINES)} messages are as expected")


main()
