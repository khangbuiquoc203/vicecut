//! Routes already ported to Rust, answered before the proxy to the original.
//!
//! `units.rs` is rewritten by `rust-anything app wire`, which needs a unit crate made by `bridge`;
//! the ported layers are crates of their own (ADR-006, ADR-020), so they are routed here.
//! Kill switch: `RUST_ANYTHING_UNIT_WEB=original` sends every request to the original again.

use axum::Router;

use crate::original::Original;

pub fn router() -> Router<Original> {
    if std::env::var_os("RUST_ANYTHING_UNIT_WEB").is_some_and(|v| v == "original") {
        return Router::new();
    }
    vicecut_adapters::web::with_security_headers(vicecut_adapters::web::router())
}
