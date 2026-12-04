//! The ported system routes answer as the Python API does (`rust/app-cases/http/a001-healthz`).

#![expect(
    clippy::expect_used,
    reason = "a test helper that cannot build its request should fail the test"
)]

use axum::{
    Router,
    body::Body,
    http::{Request, StatusCode, header},
};
use http_body_util::BodyExt;
use tower::ServiceExt;
use vicecut_adapters::web;

const CSP: &str = "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self' \
     'sha256-nzTgYzXYDNe6BAHiiI7NNlfK8n/auuOAhh2t92YvuXo='; script-src 'self'; connect-src 'self'; \
     frame-ancestors 'none'";

fn app() -> Router {
    web::with_security_headers(web::router())
}

async fn get(path: &str) -> axum::response::Response {
    let request = Request::get(path).body(Body::empty()).expect("a request");
    app().oneshot(request).await.expect("an answer")
}

#[tokio::test]
async fn healthz_answers_ok_as_json() {
    let response = get("/api/v1/healthz").await;
    assert_eq!(response.status(), StatusCode::OK);
    assert_eq!(response.headers()[header::CONTENT_TYPE], "application/json");
    let body = response
        .into_body()
        .collect()
        .await
        .expect("a body")
        .to_bytes();
    assert_eq!(&body[..], br#"{"status":"ok"}"#);
}

#[tokio::test]
async fn every_answer_carries_the_security_headers() {
    let response = get("/api/v1/healthz").await;
    let headers = response.headers();
    assert_eq!(headers[header::CONTENT_SECURITY_POLICY], CSP);
    assert_eq!(headers[header::X_CONTENT_TYPE_OPTIONS], "nosniff");
    assert_eq!(headers[header::REFERRER_POLICY], "same-origin");
}
