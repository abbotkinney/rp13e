//! Device-scoped authentication and authenticated blob API.
//! The service sits behind Render's HTTPS edge and deliberately enables no CORS.
use std::{
    path::PathBuf,
    sync::{
        atomic::{AtomicU64, Ordering},
        Arc,
    },
};

use axum::{
    body::Bytes,
    extract::{DefaultBodyLimit, Path, State},
    http::{header, HeaderMap, StatusCode},
    response::{IntoResponse, Response},
    routing::{get, post},
    Json, Router,
};
use rand::{rngs::OsRng, RngCore};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use subtle::ConstantTimeEq;
use tokio::io::AsyncWriteExt;

const MAX_BLOB_BYTES: usize = 20 * 1024 * 1024;
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(0);

#[derive(Clone)]
pub struct BlobState {
    directory: Arc<PathBuf>,
    enrollment_hash: Arc<[u8]>,
    admin_hash: Arc<[u8]>,
}

impl BlobState {
    pub fn new(directory: PathBuf, enrollment_secret: String, admin_secret: String) -> Self {
        Self {
            directory: Arc::new(directory),
            enrollment_hash: Arc::from(hash_secret(&enrollment_secret)),
            admin_hash: Arc::from(hash_secret(&admin_secret)),
        }
    }

    pub fn initialize(&self) -> Result<(), String> {
        std::fs::create_dir_all(self.directory.as_ref()).map_err(|e| e.to_string())?;
        let conn = self.db().map_err(|e| e.to_string())?;
        conn.execute_batch(
            "PRAGMA journal_mode=WAL;
             CREATE TABLE IF NOT EXISTS devices (
               device_id TEXT PRIMARY KEY,
               token_hash BLOB NOT NULL UNIQUE,
               label TEXT NOT NULL,
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               revoked_at TEXT
             );",
        )
        .map_err(|e| e.to_string())?;
        Ok(())
    }

    fn db(&self) -> rusqlite::Result<Connection> {
        Connection::open(self.directory.join("identity.sqlite"))
    }

    fn path_for(&self, hex: &str) -> Option<PathBuf> {
        if hex.len() != 16 || !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        Some(self.directory.join(hex.to_ascii_lowercase()))
    }

    fn valid_device_token(&self, headers: &HeaderMap) -> bool {
        let Some(token) = bearer(headers) else { return false };
        let Ok(conn) = self.db() else { return false };
        let digest = hash_secret(token);
        conn.query_row(
            "SELECT EXISTS(SELECT 1 FROM devices WHERE token_hash=?1 AND revoked_at IS NULL)",
            params![digest.as_slice()],
            |row| row.get::<_, bool>(0),
        ).unwrap_or(false)
    }

    fn valid_admin(&self, headers: &HeaderMap) -> bool {
        let Some(token) = bearer(headers) else { return false };
        let digest = hash_secret(token);
        digest.len() == self.admin_hash.len()
            && bool::from(digest.as_slice().ct_eq(self.admin_hash.as_ref()))
    }
}

fn hash_secret(value: &str) -> Vec<u8> {
    Sha256::digest(value.as_bytes()).to_vec()
}

fn bearer(headers: &HeaderMap) -> Option<&str> {
    headers.get(header::AUTHORIZATION)?.to_str().ok()?.strip_prefix("Bearer ")
}

#[derive(Deserialize)]
struct RegisterRequest {
    invite_code: String,
    device_name: String,
}

#[derive(Deserialize, Serialize)]
struct RegisterResponse {
    device_id: String,
    device_token: String,
    warning: String,
}

pub fn router(state: BlobState) -> Router {
    Router::new()
        .route("/health", get(health))
        .route("/api/devices/register", post(register_device))
        .route("/api/devices/:device_id/revoke", post(revoke_device))
        .route("/api/blobs/:hex", get(get_blob).post(put_blob))
        .layer(DefaultBodyLimit::max(MAX_BLOB_BYTES))
        .with_state(state)
}

async fn health() -> StatusCode {
    StatusCode::NO_CONTENT
}

async fn register_device(
    State(state): State<BlobState>,
    Json(request): Json<RegisterRequest>,
) -> Response {
    let supplied = hash_secret(&request.invite_code);
    if supplied.len() != state.enrollment_hash.len()
        || !bool::from(supplied.as_slice().ct_eq(state.enrollment_hash.as_ref()))
    {
        return StatusCode::UNAUTHORIZED.into_response();
    }
    let label = request.device_name.trim();
    if label.is_empty() || label.len() > 80 {
        return StatusCode::BAD_REQUEST.into_response();
    }

    let mut random = [0u8; 32];
    OsRng.fill_bytes(&mut random);
    let device_token = format!("cb1_{}", hex::encode(random));
    let mut id_bytes = [0u8; 8];
    OsRng.fill_bytes(&mut id_bytes);
    let device_id = hex::encode(id_bytes);
    let digest = hash_secret(&device_token);

    let result = state.db().and_then(|conn| {
        conn.execute(
            "INSERT INTO devices (device_id, token_hash, label) VALUES (?1, ?2, ?3)",
            params![device_id, digest, label],
        )
    });
    if result.is_err() {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    }

    Json(RegisterResponse {
        device_id,
        device_token,
        warning: "Store this token securely. It is shown only once; revoke the device if lost.".to_string(),
    }).into_response()
}

async fn revoke_device(
    State(state): State<BlobState>,
    Path(device_id): Path<String>,
    headers: HeaderMap,
) -> Response {
    if !state.valid_admin(&headers) {
        return StatusCode::UNAUTHORIZED.into_response();
    }
    match state.db().and_then(|conn| conn.execute(
        "UPDATE devices SET revoked_at=CURRENT_TIMESTAMP WHERE device_id=?1 AND revoked_at IS NULL",
        params![device_id],
    )) {
        Ok(1) => StatusCode::NO_CONTENT.into_response(),
        Ok(_) => StatusCode::NOT_FOUND.into_response(),
        Err(_) => StatusCode::INTERNAL_SERVER_ERROR.into_response(),
    }
}

async fn get_blob(
    State(state): State<BlobState>,
    Path(hex): Path<String>,
    headers: HeaderMap,
) -> Response {
    if !state.valid_device_token(&headers) {
        return StatusCode::UNAUTHORIZED.into_response();
    }
    let Some(path) = state.path_for(&hex) else {
        return StatusCode::BAD_REQUEST.into_response();
    };
    match tokio::fs::read(path).await {
        Ok(data) => (
            StatusCode::OK,
            [(header::CONTENT_TYPE, "application/octet-stream"), (header::CACHE_CONTROL, "no-store")],
            data,
        ).into_response(),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => StatusCode::NOT_FOUND.into_response(),
        Err(_) => StatusCode::INTERNAL_SERVER_ERROR.into_response(),
    }
}

async fn put_blob(
    State(state): State<BlobState>,
    Path(hex): Path<String>,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    if !state.valid_device_token(&headers) {
        return StatusCode::UNAUTHORIZED.into_response();
    }
    let Some(path) = state.path_for(&hex) else {
        return StatusCode::BAD_REQUEST.into_response();
    };
    if body.len() > MAX_BLOB_BYTES {
        return StatusCode::PAYLOAD_TOO_LARGE.into_response();
    }
    if tokio::fs::metadata(&path).await.is_ok() {
        return StatusCode::OK.into_response();
    }
    if tokio::fs::create_dir_all(state.directory.as_ref()).await.is_err() {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    }

    let sequence = TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed);
    let temp_path = state.directory.join(format!(".upload-{}-{sequence}.tmp", std::process::id()));
    let write_result = async {
        let mut file = tokio::fs::OpenOptions::new().write(true).create_new(true).open(&temp_path).await?;
        file.write_all(&body).await?;
        file.sync_all().await?;
        drop(file);
        match tokio::fs::hard_link(&temp_path, &path).await {
            Ok(()) => Ok(StatusCode::CREATED),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => Ok(StatusCode::OK),
            Err(error) => Err(error),
        }
    }.await;
    let _ = tokio::fs::remove_file(&temp_path).await;

    match write_result {
        Ok(status) => status.into_response(),
        Err(_) => StatusCode::INTERNAL_SERVER_ERROR.into_response(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::body::to_bytes;

    fn test_state() -> (BlobState, PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "chirp-device-api-test-{}-{}",
            std::process::id(),
            TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed)
        ));
        let state = BlobState::new(
            dir.clone(),
            "test-enrollment-secret-long-enough".into(),
            "test-admin-secret-long-enough-123456".into(),
        );
        state.initialize().unwrap();
        (state, dir)
    }

    async fn enroll(state: &BlobState) -> String {
        let response = register_device(
            State(state.clone()),
            Json(RegisterRequest {
                invite_code: "test-enrollment-secret-long-enough".into(),
                device_name: "test device".into(),
            }),
        ).await;
        assert_eq!(response.status(), StatusCode::OK);
        let body = to_bytes(response.into_body(), 4096).await.unwrap();
        serde_json::from_slice::<RegisterResponse>(&body).unwrap().device_token
    }

    fn auth(token: &str) -> HeaderMap {
        let mut headers = HeaderMap::new();
        headers.insert(header::AUTHORIZATION, format!("Bearer {token}").parse().unwrap());
        headers
    }

    #[tokio::test]
    async fn individual_device_token_can_upload_and_download() {
        let (state, dir) = test_state();
        let token = enroll(&state).await;
        let hex = "0123456789abcdef".to_string();
        let stored = put_blob(State(state.clone()), Path(hex.clone()), auth(&token), Bytes::from_static(b"chirp data")).await;
        assert_eq!(stored.status(), StatusCode::CREATED);
        let fetched = get_blob(State(state), Path(hex), auth(&token)).await;
        assert_eq!(fetched.status(), StatusCode::OK);
        let body = to_bytes(fetched.into_body(), MAX_BLOB_BYTES).await.unwrap();
        assert_eq!(&body[..], b"chirp data");
        let _ = tokio::fs::remove_dir_all(dir).await;
    }

    #[tokio::test]
    async fn revoked_device_token_is_rejected() {
        let (state, dir) = test_state();
        let token = enroll(&state).await;
        let mut admin = HeaderMap::new();
        admin.insert(header::AUTHORIZATION, "Bearer test-admin-secret-long-enough-123456".parse().unwrap());
        let response = revoke_device(State(state.clone()), Path({
            let conn = state.db().unwrap();
            conn.query_row("SELECT device_id FROM devices LIMIT 1", [], |row| row.get::<_, String>(0)).unwrap()
        }), admin).await;
        assert_eq!(response.status(), StatusCode::NO_CONTENT);
        let response = get_blob(State(state), Path("0123456789abcdef".into()), auth(&token)).await;
        assert_eq!(response.status(), StatusCode::UNAUTHORIZED);
        let _ = tokio::fs::remove_dir_all(dir).await;
    }

    #[tokio::test]
    async fn rejects_bad_enrollment_and_path_traversal() {
        let (state, dir) = test_state();
        let response = register_device(State(state.clone()), Json(RegisterRequest {
            invite_code: "wrong".into(),
            device_name: "test".into(),
        })).await;
        assert_eq!(response.status(), StatusCode::UNAUTHORIZED);
        let response = get_blob(State(state), Path("../secrets".into()), auth("bad-token")).await;
        assert_eq!(response.status(), StatusCode::UNAUTHORIZED);
        let _ = tokio::fs::remove_dir_all(dir).await;
    }
}
