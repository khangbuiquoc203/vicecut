//! The web API (`adapters/web`): routes only parse, call the application and map the answer.

mod security_headers;
mod system;

use axum::Router;

pub use security_headers::with_security_headers;

/// The API routes already ported to Rust, under `/api/v1`.
pub fn router<S: Clone + Send + Sync + 'static>() -> Router<S> {
    Router::new().nest("/api/v1", system::router())
}
