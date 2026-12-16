//! Chirp Bridge HTTPS web entry point.
use std::{env, net::SocketAddr, path::PathBuf};

use cb_daemon::blob_api::{router, BlobState};
use tower_http::services::ServeDir;

#[tokio::main]
async fn main() {
    let enrollment = env::var("CHIRP_ENROLLMENT_SECRET")
        .expect("CHIRP_ENROLLMENT_SECRET must be configured");
    let admin = env::var("CHIRP_ADMIN_SECRET")
        .expect("CHIRP_ADMIN_SECRET must be configured");
    if enrollment.len() < 32 || admin.len() < 32 {
        panic!("Enrollment and admin secrets must each contain at least 32 characters");
    }

    let port = env::var("PORT").unwrap_or_else(|_| "8080".to_string());
    let bind: SocketAddr = env::var("CHIRP_BIND")
        .unwrap_or_else(|_| format!("0.0.0.0:{port}"))
        .parse()
        .expect("CHIRP_BIND must be a valid socket address");
    let dir = PathBuf::from(env::var("CHIRP_BLOB_DIR").unwrap_or_else(|_| "./blobs".into()));
    let state = BlobState::new(dir, enrollment, admin);
    state.initialize().expect("initialize device identity store");
    let app = router(state)
        .fallback_service(ServeDir::new("client").append_index_html_on_directories(true));

    let listener = tokio::net::TcpListener::bind(bind).await.expect("bind daemon listener");
    println!("Chirp Bridge web/API listening on {bind}");
    axum::serve(listener, app).await.expect("serve Chirp Bridge API");
}
