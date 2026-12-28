//! `upstream-lock check|show|accept <codec folder>`
//! `upstream-lock newer <codec folder> <library> <folder with another version of it>`

use anyhow::{Result, bail};
use std::path::Path;
use upstream_lock::{Codec, check};

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args.as_slice() {
        ["check", folder] => check(Path::new(folder)),
        // What there is to deal with, without failing.
        ["show", folder] => show(&Codec::open(Path::new(folder))?),
        ["newer", folder, library, root] => {
            show(&Codec::open(Path::new(folder))?.with_other_version(library, Path::new(root)))
        }
        ["accept", folder] => Codec::open(Path::new(folder))?.accept(),
        _ => bail!(
            "usage: upstream-lock check|show|accept <codec folder>\n       \
             upstream-lock newer <codec folder> <library> <folder of another version>"
        ),
    }
}

fn show(codec: &Codec) -> Result<()> {
    for problem in codec.problems()? {
        println!("{problem}");
    }
    Ok(())
}
