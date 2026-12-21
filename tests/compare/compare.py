#!/usr/bin/env python3
"""Gives random arguments to the parser and to clap, and checks that both read them the same way.

compare.py READER READER_WITH_CLAP [cases] [seed]
"""

import collections
import random
import re
import subprocess
import sys

PLAIN = """-v -n -j -l -s -o -q -h -V --verbose --dry-run --jobs --level --skip --out --help --version --verbos --verbose=
--verbose=1 --jobs=3 --jobs=300 --jobs= --jobs=+3 --level=-5 --level=x --skip=a --skip= --skip==b --out=o --out= -j3 -j=3 -vj3 -vnj 3 -vo
-ooo -oa/b -o=x -l-4 -vvn -s=q -sab -- - 1 65535 65536 007 -1 a b=c""".split() + ["", "a b", "\udcff\udcfe", "--skip=\udcff",
    "--out=\udcff", "-o\udcff", "-\udcff", "--\udcff", "--no\udcffpe=3", "é", "-é", "-vé"]
NESTED = """-v -n -f -vn --verbose --name --name=x -nx -n=x add add add take-away take-away list one two two -- - 5 -5 127 128 x
--force -fv -h --help --number --verbose=x""".split() + ["", "\udcff", "ad"]


def bent(pick, arg):
    """The argument with a byte more, a byte less or another one."""
    text = bytearray(arg.encode("utf-8", "surrogateescape"))
    at = pick.randint(0, len(text))
    text[at:at + pick.randint(0, 1)] = pick.choice((b"", b"-", b"=", b"v", b"0", bytes([pick.randrange(256)])))
    return bytes(text).decode("utf-8", "surrogateescape")


def case(pick):
    kind, args = plain_case(pick)
    return kind, [bent(pick, arg) if pick.random() < 0.05 else arg for arg in args]


def plain_case(pick):
    if pick.random() < 0.5:
        args = pick.choices(PLAIN, k=pick.choice((0, 1, 2, 3, 3, 4, 5, 6, 8)))
        if pick.random() < 0.7:  # Most random lines lack what has to be there.
            args[:0] = pick.choice((["--out=o"], ["-o", "p"], ["-op"]))
            args.insert(pick.randint(1, len(args)) if args[0] != "-o" else pick.randint(2, len(args)), "12")
        return "P", args
    return "N", pick.choices(NESTED, k=pick.choice((0, 1, 2, 2, 3, 3, 4, 5, 6)))


def run(program, cases):
    lines = "".join(kind + "".join(" " + arg.encode("utf-8", "surrogateescape").hex() for arg in args) + "\n" for kind, args in cases)
    done = subprocess.run([program], input=lines.encode(), capture_output=True, check=False)
    if done.returncode:
        sys.exit(f"{program} ended with {done.returncode}: {done.stderr[-2000:]!r}")
    return done.stdout.decode().splitlines()


def main():
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 200_000
    pick = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
    cases = [case(pick) for _ in range(count)]
    ours, theirs = run(sys.argv[1], cases), run(sys.argv[2], cases)
    if not len(cases) == len(ours) == len(theirs):
        sys.exit(f"{len(cases)} cases, but {len(ours)} and {len(theirs)} answers")
    accepted, wrong, empty, zero, reasons, examples = 0, 0, 0, 0, collections.Counter(), {}
    for (kind, args), our, their in zip(cases, ours, theirs):
        both_refuse = our.startswith("error") and their.startswith("error")
        accepted += our == their and not both_refuse
        if our == their:
            continue
        if " out x " in our + " " and their == "error: no value":
            empty += 1  # clap refuses an empty path. This library leaves that to the program.
        elif our == "error: bad value" and any(re.search("(^|[=j])-0+$", arg) for arg in args):
            zero += 1  # clap reads -0 as an unsigned number. Rust's own parse doesn't, and neither does this library.
        elif not both_refuse:
            wrong += 1
            if wrong <= 15:
                print(f"DIFFERENT {kind} {args}\n    ours   {our}\n    clap's {their}")
        reasons[our, their] += both_refuse
        examples.setdefault((our, their), (kind, args))
    print(f"{count} lines, {accepted} accepted by both with the same result, {wrong} read differently")
    print(f"refused only by clap, for an empty path: {empty}, and only by this library, for -0: {zero}")
    print(f"refused by both, but for another reason: {sum(reasons.values())}")
    for pair, number in reasons.most_common(12):
        if number and "-v" in sys.argv:
            print(f"  {number:7} ours {pair[0]!r}, clap's {pair[1]!r}, as in {examples[pair]}")
    sys.exit(wrong != 0)


main()
