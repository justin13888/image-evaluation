//! Finds a library's source.

use crate::About;
use anyhow::{Context, Result, bail};
use globset::{Glob, GlobSetBuilder};
use std::path::{Path, PathBuf};
use std::process::Command;

pub struct Library {
    pub name: String,
    pub version: String,
    pub about: About,
    pub root: PathBuf,
}

/// The dependency `package` of the crate in `folder`, at the version Cargo.lock has.
/// `a/b` is the `b` that `a` depends on.
pub fn from_cargo(folder: &Path, package: &str) -> Result<Library> {
    // Offline works when everything for this machine is there already, as in a
    // build script. A fresh checkout may first have to download.
    let metadata = metadata(folder, true).or_else(|_| metadata(folder, false))?;
    let manifest = std::fs::canonicalize(folder.join("Cargo.toml"))?;
    let packages = metadata["packages"].as_array().context("no packages")?;
    let mut found = packages
        .iter()
        .find(|p| p["manifest_path"].as_str().map(Path::new) == Some(manifest.as_path()))
        .context("cargo does not list this adapter")?;
    let nodes = metadata["resolve"]["nodes"]
        .as_array()
        .context("no resolve")?;
    for step in package.split('/') {
        let node = nodes
            .iter()
            .find(|n| n["id"] == found["id"])
            .context("cargo did not resolve this adapter")?;
        let dependencies = node["dependencies"].as_array().context("no dependencies")?;
        found = packages
            .iter()
            .find(|p| p["name"] == step && dependencies.contains(&p["id"]))
            .with_context(|| format!("{package} is not a dependency of this adapter"))?;
    }
    let text = |key: &str| found[key].as_str().unwrap_or_default().to_owned();
    // A commit says more than a version number that does not move.
    let version = match text("source").rsplit_once('#') {
        Some((source, commit)) if source.starts_with("git+") => commit.to_owned(),
        _ => text("version"),
    };
    let root = PathBuf::from(text("manifest_path"));
    Ok(Library {
        name: text("name"),
        version,
        about: About {
            release: text("version"),
            license: text("license"),
        },
        root: root.parent().context("no folder")?.to_path_buf(),
    })
}

/// A submodule in vendor/, at the commit that is checked out.
pub fn from_vendor(folder: &Path, name: &str, license: &str) -> Result<Library> {
    let root = std::fs::canonicalize(folder.join("../../../vendor").join(name))
        .with_context(|| format!("vendor/{name} is not there"))?;
    let version = git(&root, &["rev-parse", "HEAD"])?;
    // A shallow checkout has no tags. The release is only recorded, never compared.
    let release = git(&root, &["describe", "--tags"]).unwrap_or_default();
    Ok(Library {
        name: name.to_owned(),
        version,
        about: About {
            release: release.trim_start_matches('v').to_owned(),
            license: license.to_owned(),
        },
        root,
    })
}

fn git(root: &Path, arguments: &[&str]) -> Result<String> {
    let mut command = Command::new("git");
    command
        .arg("-C")
        .arg(root)
        // A git hook exports these for the outer repository.
        .env_remove("GIT_DIR")
        .env_remove("GIT_INDEX_FILE")
        .env_remove("GIT_WORK_TREE")
        .args(arguments);
    Ok(String::from_utf8(run(&mut command)?)?.trim().to_owned())
}

/// The source files to read, in a fixed order.
pub fn files(root: &Path, wanted: &[String]) -> Result<Vec<PathBuf>> {
    let mut globs = GlobSetBuilder::new();
    for pattern in wanted {
        globs.add(Glob::new(pattern)?);
    }
    let globs = globs.build()?;
    let mut found = Vec::new();
    let mut folders = vec![root.to_path_buf()];
    while let Some(folder) = folders.pop() {
        for entry in std::fs::read_dir(&folder)? {
            let path = entry?.path();
            let name = path.file_name().unwrap_or_default().to_string_lossy();
            if path.is_dir() {
                if !matches!(name.as_ref(), "target" | "tests" | "benches" | "examples")
                    && !name.starts_with('.')
                {
                    folders.push(path);
                }
                continue;
            }
            let source = path
                .extension()
                .is_some_and(|e| ["rs", "h", "c", "cc"].iter().any(|known| e == *known));
            let relative = path.strip_prefix(root)?;
            if source && (wanted.is_empty() || globs.is_match(relative)) {
                found.push(path);
            }
        }
    }
    found.sort();
    Ok(found)
}

fn metadata(folder: &Path, offline: bool) -> Result<serde_json::Value> {
    let cargo = std::env::var("CARGO").unwrap_or_else(|_| "cargo".to_owned());
    let rustc = std::env::var("RUSTC").unwrap_or_else(|_| "rustc".to_owned());
    let host = run(Command::new(rustc).args(["--print", "host-tuple"]))?;
    let host = String::from_utf8(host)?;
    let mut command = Command::new(cargo);
    command
        .args(["metadata", "--format-version=1", "--locked"])
        .args(["--filter-platform", host.trim()])
        .arg("--manifest-path")
        .arg(folder.join("Cargo.toml"));
    if offline {
        command.arg("--offline");
    }
    Ok(serde_json::from_slice(&run(&mut command)?)?)
}

fn run(command: &mut Command) -> Result<Vec<u8>> {
    let output = command.output().with_context(|| {
        let program = command.get_program().to_string_lossy();
        format!("cannot run {program}")
    })?;
    if !output.status.success() {
        bail!("{}", String::from_utf8_lossy(&output.stderr));
    }
    Ok(output.stdout)
}
