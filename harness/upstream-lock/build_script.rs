//! The build script of every Rust codec: an upstream change that nobody has
//! dealt with is a build error.

fn main() {
    upstream_lock::check_in_build_script();
}
