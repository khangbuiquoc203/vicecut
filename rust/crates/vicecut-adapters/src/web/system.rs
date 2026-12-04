//! System routes (`adapters/web/routers/studio.py`). Only the public ones are ported so far: the
//! others sit behind the sign-in guard, which is not ported yet.

use axum::{Json, Router, routing::get};
use serde::Serialize;

/// The body of `GET /api/v1/healthz`.
#[derive(Debug, Serialize)]
struct HealthOut {
    status: &'static str,
}

pub(super) fn router<S: Clone + Send + Sync + 'static>() -> Router<S> {
    Router::new().route("/healthz", get(healthz))
}

/// Public: answers `{"status": "ok"}` while the server runs.
async fn healthz() -> Json<HealthOut> {
    Json(HealthOut { status: "ok" })
}
