//! Notices when a codec library changes something its adapter was written for.
//!
//! `codec.toml` names the library's configuration types. This crate reads them
//! from the library's own source and compares them with `upstream.lock`, which
//! records them as they were when a person last looked. A difference stops the
//! build and names the hand-written lines it affects. `./bench review <codec>`
//! shows it and records the new state.

mod parse;
mod source;

use anyhow::{Context, Result, bail};
use globset::Glob;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::path::{Path, PathBuf};

/// The parts of `codec.toml` that say what to watch. Python reads the rest.
#[derive(Deserialize)]
struct CodecFile {
    #[serde(default)]
    upstream: Vec<Upstream>,
    /// Settings that are left out on purpose, with the reason. Names may use `*`.
    #[serde(default)]
    excluded: BTreeMap<String, String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Upstream {
    /// A dependency of the adapter (`image/png` is the one that `image` uses), or
    /// a folder in vendor/.
    #[serde(rename = "crate")]
    package: Option<String>,
    vendor: Option<String>,
    /// Needed for vendor/. Cargo knows it for a crate.
    license: Option<String>,
    /// Structs whose fields and builder methods, are settings. In C also enums, whose constants are.
    #[serde(default)]
    types: Vec<String>,
    /// C functions that change a setting, such as `jpegli_set_*`.
    #[serde(default)]
    functions: Vec<String>,
    /// Types and functions whose whole text matters: the values of a setting, defaults.
    #[serde(default)]
    bodies: Vec<String>,
    /// Where to look. Everything, if empty.
    #[serde(default)]
    files: Vec<String>,
    /// Files a hand-written fact relies on, or whose settings a parser cannot see.
    #[serde(default)]
    cited: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Item {
    /// The declaration. Whitespace does not count.
    pub code: String,
    #[serde(default, skip_serializing_if = "String::is_empty")]
    pub doc: String,
    /// False for text that is only watched, such as a function with defaults.
    #[serde(default = "yes", skip_serializing_if = "is_true")]
    pub setting: bool,
}

fn yes() -> bool {
    true
}

#[allow(clippy::trivially_copy_pass_by_ref)] // the signature serde needs
fn is_true(value: &bool) -> bool {
    *value
}

/// Shown to readers. The version in `Lock::versions` is what counts.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct About {
    /// Empty if the library has never been released.
    pub release: String,
    pub license: String,
}

#[derive(Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Lock {
    /// Library: version or commit.
    pub versions: BTreeMap<String, String>,
    #[serde(default)]
    pub about: BTreeMap<String, About>,
    pub items: BTreeMap<String, Item>,
    #[serde(default)]
    pub cited: BTreeMap<String, String>,
}

const HEADER: &str =
    "# What the adapter was written for. Written by `./bench review`; do not edit.\n\n";

/// One codec folder: `implementations/<language>/<codec>`.
pub struct Codec {
    folder: PathBuf,
    file: CodecFile,
    /// Look for this library in this folder instead of where it is built from.
    instead: Option<(String, PathBuf)>,
}

impl Codec {
    pub fn open(folder: &Path) -> Result<Self> {
        let path = folder.join("codec.toml");
        let text = std::fs::read_to_string(&path)
            .with_context(|| format!("cannot read {}", path.display()))?;
        let file = toml::from_str(&text).with_context(|| path.display().to_string())?;
        Ok(Self {
            folder: folder.to_path_buf(),
            file,
            instead: None,
        })
    }

    /// As if `library` were the version whose source is in `root`.
    #[must_use]
    pub fn with_other_version(mut self, library: &str, root: &Path) -> Self {
        self.instead = Some((library.to_owned(), root.to_path_buf()));
        self
    }

    /// What was recorded when a person last looked.
    pub fn recorded(&self) -> Result<Lock> {
        let path = self.folder.join("upstream.lock");
        match std::fs::read_to_string(&path) {
            Ok(text) => toml::from_str(&text).with_context(|| path.display().to_string()),
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(Lock::default()),
            Err(e) => Err(e).with_context(|| path.display().to_string()),
        }
    }

    fn record(&self, lock: &Lock) -> Result<()> {
        let text = format!("{HEADER}{}", toml::to_string(lock)?);
        std::fs::write(self.folder.join("upstream.lock"), text)?;
        Ok(())
    }

    /// What the library's source says now.
    pub fn current(&self) -> Result<Lock> {
        let mut lock = Lock::default();
        for upstream in &self.file.upstream {
            let mut library = match (&upstream.package, &upstream.vendor, &upstream.license) {
                (Some(package), None, None) => source::from_cargo(&self.folder, package)?,
                (None, Some(vendor), Some(license)) => {
                    source::from_vendor(&self.folder, vendor, license)?
                }
                _ => bail!("each [[upstream]] needs `crate`, or `vendor` and `license`"),
            };
            if let Some((name, root)) = &self.instead
                && *name == library.name
            {
                library.root.clone_from(root);
            }
            lock.about.insert(library.name.clone(), library.about);
            lock.versions.insert(library.name.clone(), library.version);
            let wanted = parse::Wanted {
                types: &upstream.types,
                functions: globs(&upstream.functions)?,
                bodies: &upstream.bodies,
            };
            let mut found = BTreeSet::new();
            let empty =
                wanted.types.is_empty() && wanted.functions.is_empty() && wanted.bodies.is_empty();
            // Only its version is watched.
            let files = if empty {
                Vec::new()
            } else {
                source::files(&library.root, &upstream.files)?
            };
            for path in files {
                parse::read(&path, &wanted, &mut lock.items, &mut found)
                    .with_context(|| path.display().to_string())?;
            }
            for name in upstream.types.iter().chain(&upstream.bodies) {
                if !found.contains(name) {
                    bail!("{}: found nothing called `{name}`", library.name);
                }
            }
            for name in &upstream.cited {
                let text = std::fs::read(library.root.join(name))
                    .with_context(|| format!("{}: cannot read {name}", library.name))?;
                let digest = Sha256::digest(&text);
                let short = digest[..8].iter().fold(String::new(), |mut out, byte| {
                    let _ = write!(out, "{byte:02x}");
                    out
                });
                lock.cited.insert(format!("{}/{name}", library.name), short);
            }
        }
        join_fields_and_methods(&mut lock.items);
        Ok(lock)
    }

    /// Everything a person has to deal with, one line each. Empty when all is well.
    pub fn problems(&self) -> Result<Vec<String>> {
        let (recorded, current) = (self.recorded()?, self.current()?);
        let uses = self.uses()?;
        let mut problems = changes(&recorded, &current, &uses);
        problems.extend(self.coverage(&current, &uses)?);
        Ok(problems)
    }

    /// Records the current state, unless something is still neither wired nor excluded.
    pub fn accept(&self) -> Result<()> {
        let current = self.current()?;
        let open = self.coverage(&current, &self.uses()?)?;
        if !open.is_empty() {
            bail!("deal with these first:\n  {}", open.join("\n  "));
        }
        self.record(&current)
    }

    /// Every setting is either wired or left out with a reason, and neither names
    /// something the library does not have.
    fn coverage(&self, current: &Lock, uses: &BTreeMap<String, String>) -> Result<Vec<String>> {
        let mut problems = Vec::new();
        let excluded = self
            .file
            .excluded
            .keys()
            .map(|name| Ok((name, Glob::new(name)?.compile_matcher())))
            .collect::<Result<Vec<_>>>()?;
        let settings = || current.items.iter().filter(|(_, item)| item.setting);
        for (name, _) in settings() {
            let left_out = excluded.iter().any(|(_, glob)| glob.is_match(name));
            match (uses.get(name), left_out) {
                (None, false) => problems.push(format!(
                    "{name} is neither wired nor excluded; do one of the two"
                )),
                (Some(place), true) => problems.push(format!(
                    "{name} is wired in {place} and also excluded in codec.toml"
                )),
                _ => {}
            }
        }
        for (name, glob) in &excluded {
            if !settings().any(|(setting, _)| glob.is_match(setting)) {
                problems.push(format!(
                    "codec.toml excludes {name}, which matches no setting"
                ));
            }
        }
        for (name, place) in uses {
            if !current.items.contains_key(name) {
                problems.push(format!("{place} wires {name}, which does not exist"));
            }
        }
        Ok(problems)
    }

    /// Upstream setting: where the adapter wires it. Both harnesses name the
    /// upstream setting in a string that starts with `upstream:`.
    fn uses(&self) -> Result<BTreeMap<String, String>> {
        let mut uses = BTreeMap::new();
        for folder in [self.folder.join("src"), self.folder.clone()] {
            let Ok(entries) = std::fs::read_dir(&folder) else {
                continue;
            };
            let mut paths: Vec<_> = entries.collect::<std::io::Result<Vec<_>>>()?;
            paths.sort_by_key(std::fs::DirEntry::path);
            for path in paths.iter().map(std::fs::DirEntry::path) {
                if !matches!(
                    path.extension().and_then(|e| e.to_str()),
                    Some("rs" | "cpp" | "hpp")
                ) {
                    continue;
                }
                self.uses_in(&path, &mut uses)?;
            }
        }
        for shared in self.shared()? {
            self.uses_in(&shared, &mut uses)?;
        }
        Ok(uses)
    }

    fn uses_in(&self, path: &Path, uses: &mut BTreeMap<String, String>) -> Result<()> {
        let text = std::fs::read_to_string(path)?;
        let shown = path.strip_prefix(&self.folder).unwrap_or(path);
        for (number, line) in text.lines().enumerate() {
            for names in line.split("\"upstream:").skip(1) {
                let names = names.split('"').next().unwrap_or_default();
                for name in names.split_whitespace() {
                    uses.entry(name.to_owned())
                        .or_insert_with(|| format!("{}:{}", shown.display(), number + 1));
                }
            }
        }
        Ok(())
    }

    /// Harness headers this adapter includes that wire settings themselves.
    fn shared(&self) -> Result<Vec<PathBuf>> {
        let harness = self.folder.join("../../../harness/cpp");
        let mut shared = Vec::new();
        for name in ["encode.cpp", "decode.cpp"] {
            let Ok(text) = std::fs::read_to_string(self.folder.join(name)) else {
                continue;
            };
            for line in text.lines() {
                if let Some(header) = line
                    .strip_prefix("#include \"")
                    .and_then(|rest| rest.strip_suffix('"'))
                {
                    let path = harness.join(header);
                    if path.exists() {
                        shared.push(path);
                    }
                }
            }
        }
        Ok(shared)
    }
}

fn globs(names: &[String]) -> Result<Vec<globset::GlobMatcher>> {
    names
        .iter()
        .map(|name| Ok(Glob::new(name)?.compile_matcher()))
        .collect()
}

/// A public field `x` and a method `with_x` are one setting, known by the method.
fn join_fields_and_methods(items: &mut BTreeMap<String, Item>) {
    let methods: Vec<_> = items.keys().filter(|n| n.contains("::")).cloned().collect();
    for method in methods {
        let Some((owner, name)) = method.split_once("::") else {
            continue;
        };
        let Some(field) = name.strip_prefix("with_").or(name.strip_prefix("set_")) else {
            continue;
        };
        if let Some(field) = items.remove(&format!("{owner}::{field}"))
            && let Some(item) = items.get_mut(&method)
        {
            item.code = format!("{}; {}", item.code, field.code);
            if !item.doc.contains(&field.doc) {
                item.doc = format!("{} {}", item.doc, field.doc).trim().to_owned();
            }
        }
    }
}

/// What differs between two states of a library.
fn changes(old: &Lock, new: &Lock, uses: &BTreeMap<String, String>) -> Vec<String> {
    if old == &Lock::default() && new != old {
        return vec!["there is no upstream.lock yet".to_owned()];
    }
    let mut lines = Vec::new();
    let place = |name: &str| {
        uses.get(name)
            .map_or_else(String::new, |place| format!(" (used in {place})"))
    };
    for name in old
        .items
        .keys()
        .chain(new.items.keys())
        .collect::<BTreeSet<_>>()
    {
        match (old.items.get(name), new.items.get(name)) {
            (None, Some(item)) => lines.push(format!("{name} is new: {}", item.code)),
            (Some(_), None) => lines.push(format!("{name} is gone{}", place(name))),
            (Some(a), Some(b)) if a.code != b.code => lines.push(format!(
                "{name} changed{}\n    was: {}\n    now: {}",
                place(name),
                a.code,
                b.code
            )),
            (Some(a), Some(b)) if a.doc != b.doc => lines.push(format!(
                "{name} is described differently{}\n    was: {}\n    now: {}",
                place(name),
                a.doc,
                b.doc
            )),
            _ => {}
        }
    }
    for name in old
        .cited
        .keys()
        .chain(new.cited.keys())
        .collect::<BTreeSet<_>>()
    {
        if old.cited.get(name) != new.cited.get(name) {
            lines.push(format!(
                "{name} changed; check what codec.toml says with it as the source"
            ));
        }
    }
    for (name, version) in &new.versions {
        if old.versions.get(name) != Some(version) {
            let was = old.versions.get(name).map_or("nothing", String::as_str);
            lines.push(format!(
                "{name} went from {was} to {version}; check any source on the web"
            ));
        }
    }
    lines
}

/// For `build.rs`: stop the build if the library changed.
pub fn check_in_build_script() {
    let folder = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").expect("set by cargo"));
    for watched in [
        "codec.toml",
        "upstream.lock",
        "src",
        "Cargo.toml",
        "../../../Cargo.lock",
    ] {
        println!("cargo::rerun-if-changed={watched}");
    }
    if let Err(message) = check(&folder) {
        println!(
            "cargo::error={}",
            message.to_string().replace('\n', "\ncargo::error=")
        );
    }
}

/// Fails with everything that needs a person's attention.
pub fn check(folder: &Path) -> Result<()> {
    let problems = Codec::open(folder)?.problems()?;
    if problems.is_empty() {
        return Ok(());
    }
    let name = folder.file_name().unwrap_or_default().to_string_lossy();
    bail!(
        "{name}: the library is not what this adapter was written for\n  {}\n\
         Update the adapter or codec.toml, then run `./bench review {name}`.",
        problems.join("\n  ")
    )
}
