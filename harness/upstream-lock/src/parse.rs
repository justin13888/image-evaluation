//! Reads settings out of Rust and C source.

use crate::Item;
use anyhow::{Context, Result};
use globset::GlobMatcher;
use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use tree_sitter::{Node, Parser};

pub struct Wanted<'a> {
    pub types: &'a [String],
    pub functions: Vec<GlobMatcher>,
    pub bodies: &'a [String],
}

struct Reader<'a> {
    text: &'a str,
    wanted: &'a Wanted<'a>,
    items: &'a mut BTreeMap<String, Item>,
    found: &'a mut BTreeSet<String>,
}

/// Add every wanted item in one file to `items`, and the wanted names that were
/// there to `found`.
pub fn read(
    path: &Path,
    wanted: &Wanted,
    items: &mut BTreeMap<String, Item>,
    found: &mut BTreeSet<String>,
) -> Result<()> {
    let bytes = std::fs::read(path)?;
    let text = String::from_utf8_lossy(&bytes);
    let named = |name: &String| text.contains(name.as_str());
    if wanted.functions.is_empty() && !wanted.types.iter().chain(wanted.bodies).any(named) {
        return Ok(());
    }
    let rust = path.extension().is_some_and(|e| e == "rs");
    let text = if rust {
        text.into_owned()
    } else {
        without_export_macros(&text)
    };
    let mut parser = Parser::new();
    parser.set_language(&if rust {
        tree_sitter_rust::LANGUAGE.into()
    } else {
        tree_sitter_cpp::LANGUAGE.into()
    })?;
    let tree = parser.parse(&text, None).context("cannot parse")?;
    let mut reader = Reader {
        text: &text,
        wanted,
        items,
        found,
    };
    if rust {
        reader.rust(tree.root_node());
    } else {
        reader.c(tree.root_node());
    }
    Ok(())
}

/// `JXL_EXPORT` and the like at the start of a line are not C to a parser that does
/// not see what they stand for.
fn without_export_macros(text: &str) -> String {
    let exports = ["_EXPORT", "_API", "_EXTERN", "_NODISCARD"];
    let mut out = String::with_capacity(text.len());
    for line in text.split_inclusive('\n') {
        let mut rest = line;
        while let Some((word, after)) = rest.split_once(' ')
            && exports.iter().any(|end| word.ends_with(end))
        {
            out.extend(std::iter::repeat_n(' ', word.len() + 1));
            rest = after;
        }
        out.push_str(rest);
    }
    out
}

fn children<'t>(node: Node<'t>) -> Vec<Node<'t>> {
    let mut cursor = node.walk();
    node.named_children(&mut cursor).collect()
}

/// One line, one space between words, and no comments.
fn words(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}

impl Reader<'_> {
    fn text(&self, node: Node) -> &str {
        &self.text[node.byte_range()]
    }

    fn field<'t>(&self, node: Node<'t>, name: &str) -> Option<(Node<'t>, String)> {
        let child = node.child_by_field_name(name)?;
        Some((child, self.text(child).to_owned()))
    }

    /// Code without the comments inside it, which are not what the compiler sees.
    fn code(&self, node: Node) -> String {
        let mut out = String::new();
        let mut at = node.start_byte();
        let mut stack = vec![node];
        let mut comments = Vec::new();
        while let Some(next) = stack.pop() {
            if next.kind().ends_with("comment") {
                comments.push(next.byte_range());
            } else {
                stack.extend(children(next));
            }
        }
        comments.sort_by_key(|range| range.start);
        for range in comments {
            out.push_str(&self.text[at..range.start]);
            out.push(' ');
            at = range.end;
        }
        out.push_str(&self.text[at..node.end_byte()]);
        words(&out)
    }

    fn add(&mut self, name: String, code: String, doc: String, setting: bool) {
        // The same name twice means two versions behind a compile-time switch.
        self.items
            .entry(name)
            .and_modify(|item| {
                if !item.code.contains(&code) {
                    item.code = format!("{} | {code}", item.code);
                }
            })
            .or_insert(Item { code, doc, setting });
    }

    /// The comments directly above an item.
    fn above(&self, node: Node) -> String {
        let mut lines = Vec::new();
        let mut row = node.start_position().row;
        let mut previous = node.prev_named_sibling();
        while let Some(comment) = previous {
            let kind = comment.kind();
            // One that is further right describes the previous field instead.
            let aligned = comment.start_position().column == node.start_position().column;
            // Rust's `///` comments end at the start of the next line.
            if kind == "attribute_item" {
                row = comment.start_position().row;
            } else if kind.ends_with("comment") && comment.end_position().row + 1 >= row && aligned
            {
                lines.push(self.comment(comment));
                row = comment.start_position().row;
            } else {
                break;
            }
            previous = comment.prev_named_sibling();
        }
        lines.reverse();
        words(&lines.join(" "))
    }

    /// The comments that start on an item's last line, and their continuation.
    fn after(&self, node: Node) -> String {
        let mut lines = Vec::new();
        let mut row = node.end_position().row;
        let mut next = node.next_named_sibling();
        let mut column = None;
        while let Some(comment) = next {
            let start = comment.start_position();
            let continues = match column {
                None => start.row == row,
                Some(column) => start.row <= row + 1 && start.column == column,
            };
            if !comment.kind().ends_with("comment") || !continues {
                break;
            }
            column = Some(start.column);
            lines.push(self.comment(comment));
            row = comment.end_position().row;
            next = comment.next_named_sibling();
        }
        words(&lines.join(" "))
    }

    fn comment(&self, node: Node) -> String {
        self.text(node)
            .lines()
            .map(|line| {
                line.trim()
                    .trim_start_matches(['/', '*', '!', '<'])
                    .trim_end_matches("*/")
                    .trim()
            })
            .collect::<Vec<_>>()
            .join(" ")
    }

    fn wants(&self, name: &str) -> bool {
        self.wanted.types.iter().any(|t| t == name)
    }

    fn rust(&mut self, node: Node) {
        for child in children(node) {
            match child.kind() {
                "mod_item" => {
                    let test = self.field(child, "name").is_some_and(|(_, n)| n == "tests");
                    if let (Some(body), false) = (child.child_by_field_name("body"), test) {
                        self.rust(body);
                    }
                }
                "struct_item" => {
                    self.body(child, "name");
                    self.rust_struct(child);
                }
                "impl_item" => self.rust_impl(child),
                "enum_item" | "function_item" | "const_item" | "static_item"
                | "macro_definition" => {
                    self.body(child, "name");
                }
                _ => {}
            }
        }
    }

    fn rust_struct(&mut self, node: Node) {
        let Some((_, name)) = self.field(node, "name") else {
            return;
        };
        if !self.wants(&name) {
            return;
        }
        self.found.insert(name.clone());
        let Some(body) = node.child_by_field_name("body") else {
            return;
        };
        for field in children(body) {
            let public = children(field)
                .iter()
                .any(|c| c.kind() == "visibility_modifier" && self.text(*c) == "pub");
            if let (true, Some((_, field_name))) = (public, self.field(field, "name")) {
                let (code, doc) = (self.code(field), self.above(field));
                self.add(format!("{name}::{field_name}"), code, doc, true);
            }
        }
    }

    fn rust_impl(&mut self, node: Node) {
        let Some((_, full)) = self.field(node, "type") else {
            return;
        };
        let name = full.split('<').next().unwrap_or_default().to_owned();
        if !self.wants(&name) {
            return;
        }
        let of = self.field(node, "trait").map(|(_, t)| t);
        if of.as_deref() == Some("Default") {
            let code = self.code(node);
            self.add(format!("{name}::default"), code, String::new(), false);
        }
        let Some(body) = node.child_by_field_name("body") else {
            return;
        };
        for method in children(body) {
            if of.is_some() || method.kind() != "function_item" {
                continue;
            }
            let public = children(method)
                .iter()
                .any(|c| c.kind() == "visibility_modifier" && self.text(*c) == "pub");
            let Some((_, method_name)) = self.field(method, "name") else {
                continue;
            };
            if !public {
                continue;
            }
            let parameters = self
                .field(method, "parameters")
                .map(|(_, p)| p)
                .unwrap_or_default();
            let returns = self
                .field(method, "return_type")
                .map(|(_, r)| r)
                .unwrap_or_default();
            let same = returns.contains("Self") || returns.contains(name.as_str());
            let takes_self = parameters.contains("self");
            let key = format!("{name}::{method_name}");
            let doc = self.above(method);
            if takes_self && (same || method_name.starts_with("set_")) {
                let code = method.child_by_field_name("body").map_or_else(
                    || self.code(method),
                    |body| words(&self.text[method.start_byte()..body.start_byte()]),
                );
                self.add(key, code, doc, true);
            } else if same && !takes_self {
                // A constructor holds the defaults.
                let code = self.code(method);
                self.add(key, code, doc, false);
            }
        }
    }

    /// Record the whole text of a definition listed under `bodies`.
    fn body(&mut self, node: Node, field: &str) {
        let Some((_, declared)) = self.field(node, field) else {
            return;
        };
        let name = declared.split('(').next().unwrap_or_default().trim();
        let name = name.trim_start_matches('*').trim().to_owned();
        if self.wanted.bodies.contains(&name) {
            let (code, doc) = (self.code(node), self.above(node));
            self.add(name.clone(), code, doc, false);
            self.found.insert(name);
        }
    }

    fn c(&mut self, node: Node) {
        for child in children(node) {
            match child.kind() {
                "struct_specifier" => {
                    let name = self.field(child, "name").map(|(_, n)| n);
                    self.c_type(child, name);
                }
                "enum_specifier" => {
                    let name = self.field(child, "name").map(|(_, n)| n);
                    self.c_type(child, name);
                }
                "type_definition" => {
                    let alias = self.field(child, "declarator").map(|(_, n)| n);
                    if let Some(kind) = child.child_by_field_name("type") {
                        let own = self.field(kind, "name").map(|(_, n)| n);
                        let name = [alias, own]
                            .into_iter()
                            .flatten()
                            .find(|n| self.wants(n) || self.wanted.bodies.contains(n));
                        self.c_type(kind, name);
                    }
                }
                "function_definition" => {
                    self.body(child, "declarator");
                    self.c_function(child);
                }
                "declaration" => {
                    self.c_function(child);
                    self.c(child);
                }
                _ => self.c(child),
            }
        }
    }

    fn c_type(&mut self, node: Node, name: Option<String>) {
        let (Some(name), Some(body)) = (name, node.child_by_field_name("body")) else {
            return;
        };
        if self.wanted.bodies.contains(&name) {
            let (code, doc) = (self.code(node), self.above(node));
            self.add(name.clone(), code, doc, false);
            self.found.insert(name.clone());
        }
        if !self.wants(&name) {
            return;
        }
        self.found.insert(name.clone());
        let mut fields = Vec::new();
        self.c_members(body, &mut fields);
        for member in fields {
            let doc = words(&format!("{} {}", self.above(member), self.after(member)));
            let code = self.code(member);
            if member.kind() == "enumerator" {
                if let Some((_, constant)) = self.field(member, "name") {
                    self.add(constant, code, doc, true);
                }
                continue;
            }
            let mut cursor = member.walk();
            let declared: Vec<_> = member
                .children_by_field_name("declarator", &mut cursor)
                .map(|d| self.text(d).to_owned())
                .collect();
            for declarator in declared {
                let field = declarator
                    .split(['[', '('])
                    .next()
                    .unwrap_or_default()
                    .trim_start_matches(['*', ' '])
                    .trim();
                self.add(format!("{name}::{field}"), code.clone(), doc.clone(), true);
            }
        }
    }

    /// Fields and enumerators, also those inside `#if`.
    fn c_members<'t>(&self, node: Node<'t>, out: &mut Vec<Node<'t>>) {
        for child in children(node) {
            match child.kind() {
                "field_declaration" | "enumerator" => out.push(child),
                kind if kind.starts_with("preproc_") => self.c_members(child, out),
                _ => {}
            }
        }
    }

    fn c_function(&mut self, node: Node) {
        let Some((_, declarator)) = self.field(node, "declarator") else {
            return;
        };
        let name = declarator.split('(').next().unwrap_or_default();
        let name = name.trim_start_matches(['*', ' ']).trim().to_owned();
        if self
            .wanted
            .functions
            .iter()
            .any(|glob| glob.is_match(&name))
        {
            let end = node
                .child_by_field_name("body")
                .map_or(node.end_byte(), |body| body.start_byte());
            let code = words(&self.text[node.start_byte()..end]);
            let doc = self.above(node);
            self.add(name, code, doc, true);
        }
    }
}
