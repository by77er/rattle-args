//! What ../reader does, with clap.

use clap::error::ErrorKind;
use clap::{Parser, Subcommand};
use std::ffi::OsString;
use std::io::Read;
use std::os::unix::ffi::{OsStrExt, OsStringExt};
use std::path::PathBuf;

#[derive(Parser)]
#[command(name = "reader", disable_help_subcommand = true)]
pub struct Plain {
    #[arg(short, long)]
    pub verbose: bool,
    #[arg(short, long = "dry-run")]
    pub noop: bool,
    #[arg(short, long, default_value = "4")]
    pub jobs: u8,
    #[arg(short, long)]
    pub level: Option<i32>,
    #[arg(short, long = "skip")]
    pub skip: Vec<String>,
    #[arg(short, long = "out")]
    pub out: PathBuf,
    pub first: u16,
    pub rest: Vec<OsString>,
}

#[derive(Parser)]
#[command(name = "reader", disable_help_subcommand = true)]
pub struct Nested {
    #[arg(short, long)]
    pub verbose: bool,
    #[arg(short, long)]
    pub name: Option<String>,
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Subcommand)]
pub enum Command {
    Add(Add),
    #[command(name = "take-away", disable_help_subcommand = true)]
    Remove(Remove),
    List,
}

#[derive(Parser)]
pub struct Add {
    #[arg(short, long)]
    pub verbose: bool,
    #[arg(default_value = "7")]
    pub number: i8,
}

#[derive(Parser)]
pub struct Remove {
    #[arg(short, long)]
    pub force: bool,
    #[command(subcommand)]
    pub inner: Option<Inner>,
}

#[derive(Subcommand)]
pub enum Inner {
    One,
    Two(Add),
}

fn read<A: Parser>(args: Vec<OsString>, show: fn(&A) -> String) -> String {
    match A::try_parse_from(std::iter::once(OsString::from("reader")).chain(args)) {
        Ok(it) => show(&it),
        Err(error) => format!("error: {}", match error.kind() {
            ErrorKind::DisplayHelp => "help".to_string(),
            ErrorKind::DisplayVersion => "version".to_string(),
            ErrorKind::UnknownArgument => "unknown".to_string(),
            ErrorKind::TooManyValues => "unwanted".to_string(),
            ErrorKind::InvalidSubcommand => "unknown command".to_string(),
            ErrorKind::ArgumentConflict => "repeated".to_string(),
            ErrorKind::ValueValidation | ErrorKind::InvalidUtf8 => "bad value".to_string(),
            ErrorKind::MissingRequiredArgument => "missing".to_string(),
            ErrorKind::MissingSubcommand | ErrorKind::DisplayHelpOnMissingArgumentOrSubcommand => "missing command".to_string(),
            ErrorKind::InvalidValue => "no value".to_string(),
            other => format!("{other:?}"),
        }),
    }
}

fn plain(args: Vec<OsString>) -> String {
    read(args, show_plain)
}

fn nested(args: Vec<OsString>) -> String {
    read(args, show_nested)
}

fn hex(out: &mut String, bytes: &[u8]) {
    out.push_str(" x");
    for byte in bytes {
        out.push_str(&format!("{:02x}", byte));
    }
}

fn show_plain(it: &Plain) -> String {
    let mut out = format!("plain {} {} {} {:?}", it.verbose, it.noop, it.jobs, it.level);
    for skip in &it.skip {
        hex(&mut out, skip.as_bytes());
    }
    out.push_str(" out");
    hex(&mut out, it.out.as_os_str().as_bytes());
    out.push_str(&format!(" {}", it.first));
    for rest in &it.rest {
        hex(&mut out, rest.as_os_str().as_bytes());
    }
    out
}

fn show_nested(it: &Nested) -> String {
    let mut out = format!("nested {}", it.verbose);
    if let Some(name) = &it.name {
        hex(&mut out, name.as_bytes());
    }
    match &it.command {
        Command::Add(add) => out.push_str(&format!(" add {} {}", add.verbose, add.number)),
        Command::Remove(remove) => {
            out.push_str(&format!(" remove {}", remove.force));
            match &remove.inner {
                None => {}
                Some(Inner::One) => out.push_str(" one"),
                Some(Inner::Two(add)) => out.push_str(&format!(" two {} {}", add.verbose, add.number)),
            }
        }
        Command::List => out.push_str(" list"),
    }
    out
}

fn digit(byte: u8) -> u8 {
    if byte >= b'a' { byte.wrapping_sub(b'a').wrapping_add(10) } else { byte.wrapping_sub(b'0') }
}

/// A line is P or N, and then for each argument a space and its bytes in hexadecimal.
fn arguments(line: &[u8]) -> Vec<OsString> {
    let mut args = Vec::new();
    let mut at = 1;
    while at < line.len() {
        at += 1;
        let mut arg = Vec::new();
        while at + 1 < line.len() && line[at] != b' ' {
            arg.push(digit(line[at]).wrapping_mul(16).wrapping_add(digit(line[at + 1])));
            at += 2;
        }
        args.push(OsString::from_vec(arg));
    }
    args
}

fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).unwrap();
    for line in input.split(|byte| *byte == b'\n') {
        if line.len() > 0 {
            let args = arguments(line);
            if line[0] == b'P' {
                println!("{}", plain(args));
            } else {
                println!("{}", nested(args));
            }
        }
    }
}
