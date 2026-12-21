#!/usr/bin/env python3
"""Breaks the code of args/ in many ways, and checks that a proof refuses each one. Then it breaks the options of an example,
and checks that the compiler refuses those and says why.

Run it from the repository's root:  tests/mutations.py [word]
With a word, it runs only those whose names have it. It changes only a copy of the sources. JOBS says how many run at once.
"""

import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

SCAN, FIELD, VALUE, WRITE = "args/src/scan.rt", "args/src/field.rt", "args/src/value.rt", "args/src/write.rt"
SHAPE, CHECK, BYTES, PROGRAM = "args/src/shape.rt", "args/src/check.rt", "args/src/bytes.rt", "args/src/program.rt"
MESSAGE = "args/src/message.rt"

# What it breaks, the file, the text to replace, and the new text. After that comes the function whose proof has to fail.
MUTATIONS = [
    ("an unknown option is ignored", SCAN, "Meaning::Nobody => Step::Fail { problem: Problem::UnknownOption { at } }", "Meaning::Nobody => Step::On { given: Vec::new(), mode: Mode::Open, slot }", "scan-long"),
    ("an unknown letter is ignored", SCAN, "Meaning::Nobody => return Step::Fail { problem: Problem::UnknownLetter { at, letter } },", "Meaning::Nobody => left = &left[1..],", "scan-letters"),
    ("an argument too many is ignored", SCAN, "None => Step::Fail { problem: Problem::Unexpected { at } },", "None => Step::On { given: Vec::new(), mode, slot },", "scan-word"),
    ("a flag's value is ignored", SCAN, "                if end < text.len() {\n                    Step::Fail { problem: Problem::UnwantedValue { at, option } }\n                } else {\n                    Step::On { given: one(option, at, &[]), mode: Mode::Open, slot }\n                }", "                Step::On { given: one(option, at, &[]), mode: Mode::Open, slot }", "scan-long"),
    ("the flags before a value are lost", SCAN, "given.push(Given { option, at, value: value.to_vec() });\n                    return Step::On { given,", "return Step::On { given: one(option, at, value),", "scan-letters"),
    ("an option without its value is ignored", SCAN, "Mode::Wants { option, at: asked } => Err(Problem::MissingValue { at: asked, option }),\n        _ =>", "_ =>", "scan-scan_all"),
    ("an option is taken as a value", SCAN, "if bytes::dashed(text) {\n                Step::Fail", "if false {\n                Step::Fail", "scan-step"),
    ("the equals sign is part of the value", SCAN, "&text[end + 1..]", "&text[end..]", "scan-long"),
    ("the equals sign after a letter is part of the value", SCAN, "if left[0] == b'=' { &left[1..] } else { left }", "left", "scan-letters"),
    ("an error points at the argument after it", SCAN, "Problem::UnknownOption { at }", "Problem::UnknownOption { at: at.saturating_add(1) }", "scan-long"),
    ("-- doesn't end the options", SCAN, "mode: Mode::Words, slot }\n            } else {\n                long", "mode: Mode::Open, slot }\n            } else {\n                long", "scan-step"),
    ("the next positional argument replaces this one", SCAN, "{ slot } else { slot + 1 }", "{ slot } else { slot }", "scan-word"),
    ("a subcommand is taken as a word", SCAN, "Some(command) => Step::Enter { command }", "Some(_) => word(table, Mode::Open, slot, at, text)", "scan-bare"),
    ("what was given before is lost", SCAN, "given.append(&mut more);", "given = more;", "scan-scan_all"),
    ("a second value replaces the first", FIELD, "if given.len() > 1 { Some(given[1].at) } else { None }", "None", "field-again"),
    ("a value that can't be read is left out", FIELD, "None => return Err(Problem::BadValue { at: given[at].at, option }),", "None => return Ok(values),", "AllRead generics.T-Value.reads known.args.given.now"),
    ("no value at all is fine for at least one", FIELD, "return Err(Problem::Missing { option });", "return Err(Problem::Help);", "field-gather_some"),
    ("the first of at least one is not read", FIELD, "    let first = match T::read(&given[0].value) {\n        Some(value) => value,\n        None => return Err(Problem::BadValue { at: given[0].at, option }),\n    };\n    match gather_many::<T>(option, &given[1..]) {", "    let first = match T::read(&given[0].value) {\n        Some(value) => value,\n        None => return Err(Problem::Missing { option }),\n    };\n    match gather_many::<T>(option, &given[1..]) {", "has `Missing known.args.option` (expected)"),
    ("the first of at least one is written twice", FIELD, "        let mut texts = Vec::new();\n        texts.push(first.show());\n        let mut later", "        let mut texts = Vec::new();\n        let shown = first.show();\n        texts.push(shown.clone());\n        texts.push(shown);\n        let mut later", "field-impl-Field-for-NonEmpty"),
    ("at least one takes only one value", SCAN, "Takes::Many | Takes::AtLeastOne => true,", "Takes::Many => true,", "scan"),
    ("a program's own error loses its text", MESSAGE, "    out.push_str(text);\n    out.push_str(&after_error", "    out.push_str(&after_error", "message-error_message"),
    ("a value that can't be read counts as missing", FIELD, "Some(value) => Ok(Some(value)),\n                        None => Err(Problem::BadValue { at: given[0].at, option }),", "Some(value) => Ok(Some(value)),\n                        None => Ok(None),", "field-impl-Field-for-Option"),
    ("a flag isn't written", FIELD, "        if self {\n            values.push(Vec::new());\n        }\n", "", "field-impl-Field-for-bool"),
    ("text that isn't UTF-8 is an empty one", VALUE, "Ok(text) => Some(String::from(text)),\n            Err(_) => None,", "Ok(text) => Some(String::from(text)),\n            Err(_) => Some(String::new()),", "value-impl-Value-for-String"),
    ("an option is written with one dash", WRITE, "        text.push(b'-');\n        text.append(&mut option.long.to_vec());", "        text.append(&mut option.long.to_vec());", "write-named"),
    ("words are written without --", WRITE, "    if words.len() > 0 {", "    if words.len() > 1 {", "write-write"),
    ("positional arguments are written twice", WRITE, "        if !left[0].positional {", "        if true {", "write-put_options"),
    ("a subcommand's error loses its path", SHAPE, "                path.push(level.table.commands[command]);\n", "", "shape-read_command"),
    ("a subcommand reads its own name", SHAPE, "C::Cases::read(command, level.args, at + 1)", "C::Cases::read(command, level.args, at)", "shape-read_command"),
    ("two options may share a name", CHECK, "names(long_meaning(table, long), at)", "true", "check-named"),
    ("two subcommands may share a name", CHECK, "                if found != at {\n                    return false;\n                }\n", "", "check-good_commands"),
    ("a word may belong to two places", CHECK, "_ => none_later(options, at + 1, false),", "_ => true,", "check-placed"),
    ("a bad table is let through", CHECK, "    if !is_good(table) {\n        refuse(table);\n    }", "", "check-checked"),
    ("names are the same if they begin alike", BYTES, "    if one.len() != other.len() {", "    if one.len() > other.len() {", "bytes-same"),
    ("the program's last argument is lost", PROGRAM, "    for arg in all {\n        own.push(arg);\n    }", "    let mut all = all;\n    let _ = all.next_back();\n    for arg in all {\n        own.push(arg);\n    }", "program-own_arguments"),
    ("a message reads past the arguments", MESSAGE, "if at < args.len() { args[at].as_os_str().as_bytes() } else { b\"\" }", "args[at].as_os_str().as_bytes()", "message-argument"),
    ("a message reads past a short argument", MESSAGE, "    if arg.len() < 2 {\n        return arg;\n    }\n", "", "message-long_name"),
]

TASKS = "examples/tasks/src/main.rt"
FILE = '    #[arg(short, default = "tasks.txt")]\n    pub file: PathBuf,\n'
ADD = '    #[arg(short, default = "10")]\n    pub priority: u8,\n'

# What is wrong with the program, the text to replace, the new text, and what the compiler has to say.
TABLES = [
    ("two options with one long name", FILE, FILE + '    #[arg(long = "file")]\n    pub other: bool,\n', "two_options_have_the_same_long_name"),
    ("two options with one short name", FILE, FILE + "    #[arg(short = 'f')]\n    pub other: bool,\n", "two_options_have_the_same_short_name"),
    ("two such fields in a subcommand", ADD, ADD + "    #[arg(short)]\n    pub plain: bool,\n", "two_options_have_the_same_short_name"),
    ("two subcommands with one name", 'name = "done"', 'name = "list"', "two_subcommands_have_the_same_name"),
    ("a subcommand that looks like an option", 'name = "done"', 'name = "-d"', "a_subcommand_starts_with_a_dash"),
    ("an option called help", FILE, FILE + "    pub help: bool,\n", "an_option_is_called_help_or_version"),
    ("a short -h", FILE, FILE + "    #[arg(short)]\n    pub hard: bool,\n", "a_short_name_is_the_h_of_help_or_the_v_of_version"),
    ("an option without a name", FILE, FILE + '    #[arg(long = "")]\n    pub other: bool,\n', "an_option_has_no_name"),
    ("a name with an equals sign", FILE, FILE + '    #[arg(long = "a=b")]\n    pub other: bool,\n', "a_name_has_an_equals_sign"),
    ("a short name that is a dash", FILE, FILE + "    #[arg(short = '-')]\n    pub other: bool,\n", "a_short_name_is_a_dash_or_an_equals_sign"),
    ("a flag with a default", FILE, FILE + '    #[arg(default = "true")]\n    pub other: bool,\n', "only_a_single_value_can_have_a_default"),
    ("a positional argument beside subcommands", FILE, FILE + "    #[arg(positional)]\n    pub other: String,\n", "positional_arguments_and_subcommands_are_together"),
    ("a positional flag", ADD, ADD + "    #[arg(positional)]\n    pub other: bool,\n", "a_flag_is_positional"),
    ("a repeated positional argument before another", ADD, ADD + "    #[arg(positional)]\n    pub other: Vec<String>,\n", "only_the_last_positional_argument_can_be_optional_or_repeated"),
    ("a needed positional argument after one with a default", ADD, ADD + '    #[arg(positional, default = "a")]\n    pub other: String,\n', "a_required_positional_argument_follows_one_with_a_default"),
    ("an attribute with a typo", ADD, ADD.replace("default", "defualt"), "there_is_no_such_attribute"),
]


def refusal(root, work, target, file, old, new):
    """What the compiler says of the broken code, or none if it passes."""
    package, crate = target
    trial = f"{crate}.dev"
    runfiles = root / "bazel-bin" / package / f"{trial}.runfiles"
    copy = pathlib.Path(tempfile.mkdtemp(dir=work))
    shutil.copytree(runfiles / "_main", copy / "_main")
    for entry in runfiles.iterdir():
        if entry.name not in ("_main", "MANIFEST"):
            (copy / entry.name).symlink_to(entry)
    path = copy / "_main" / file
    source = path.read_text()
    if source.count(old) != 1:
        return f"BAD MUTATION: its text is there {source.count(old)} times"
    path.chmod(0o644)
    path.write_text(source.replace(old, new))
    run = subprocess.run(
        ["nice", "-n", "15", f"{package}/{trial}"], cwd=copy / "_main", text=True, capture_output=True,
        env={**os.environ, "RATTLE_DEV_STATE": str(copy / "state")}, check=False)
    shutil.rmtree(copy, ignore_errors=True)
    return None if run.returncode == 0 else run.stdout + run.stderr


def main():
    root = pathlib.Path(__file__).resolve().parent.parent
    word = sys.argv[1] if len(sys.argv) > 1 else ""
    code, tasks = ("args", "args"), ("examples/tasks", "tasks")
    cases = [(name, code, file, old, new, expected) for name, file, old, new, expected in MUTATIONS]
    cases += [(name, tasks, TASKS, old, new, expected) for name, old, new, expected in TABLES]
    cases = [case for case in cases if word in case[0]]
    for package, crate in {case[1] for case in cases}:
        subprocess.run(["bazel", "run", "--ui_event_filters=-info", "--noshow_progress", f"//{package}:{crate}.dev"],
                       cwd=root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    missed = 0
    with tempfile.TemporaryDirectory() as work, concurrent.futures.ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as pool:
        for case, output in zip(cases, pool.map(lambda case: refusal(root, work, *case[1:5]), cases)):
            errors = [line for line in (output or "").splitlines() if line.startswith("error")]
            if output is None or output.startswith("BAD"):
                missed += 1
                print(f"MISSED   {case[0]}: {output or 'the broken code passes'}")
            elif case[5] not in output:
                missed += 1
                print(f"UNCLEAR  {case[0]}: no word of {case[5]}, but {errors[:3]}")
            else:
                print(f"refused  {case[0]}\n           {(errors + [output])[0][:150]}")
            if word:
                print(output)
    print(f"{len(cases) - missed} of {len(cases)} broken versions were refused")
    sys.exit(missed != 0)


main()
