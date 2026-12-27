//! Windows host for the bundled Anime Archive web interface.
//!
//! The default browser handles Google authorization. A short-lived loopback
//! listener accepts the paired response, and Windows Credential Manager holds
//! optional saved sessions. Collection merging stays in the shared web client.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde_json::Value;
use std::time::{Duration, Instant};
use tiny_http::{Header, Response, Server};

const ORIGIN: &str = "https://marsh-bambusha.github.io";
const SCOPE: &str = "https://www.googleapis.com/auth/drive.appdata";

fn validate(body: &str) -> Option<Value> {
    let v: Value = serde_json::from_str(body).ok()?;
    let token = v["access_token"].as_str()?;
    if token.is_empty()
        || token.len() > 8192
        || !v["scope"].as_str()?.split_whitespace().any(|s| s == SCOPE)
        || !(31..=86400).contains(&v["expires_in"].as_u64()?)
    {
        return None;
    }
    Some(v)
}

fn receive(server: Server, path: String) -> Result<Value, String> {
    let deadline = Instant::now() + Duration::from_secs(180);
    while Instant::now() < deadline {
        let Some(mut req) = server
            .recv_timeout(Duration::from_secs(1))
            .map_err(|_| "Local connection failed")?
        else {
            continue;
        };
        let origin = req
            .headers()
            .iter()
            .any(|h| h.field.equiv("Origin") && h.value.as_str() == ORIGIN);
        if req.url() != path || !origin {
            let _ = req.respond(Response::empty(403));
            continue;
        }
        let mut reply = Response::empty(204);
        for (key, val) in [
            ("Access-Control-Allow-Origin", ORIGIN),
            ("Access-Control-Allow-Methods", "POST"),
            ("Access-Control-Allow-Headers", "Content-Type"),
            ("Access-Control-Allow-Private-Network", "true"),
            ("Cache-Control", "no-store"),
        ] {
            reply.add_header(Header::from_bytes(key, val).unwrap());
        }
        if req.method().as_str() == "OPTIONS" {
            let _ = req.respond(reply);
            continue;
        }
        if req.method().as_str() != "POST" || !matches!(req.body_length(), Some(1..=16384)) {
            let _ = req.respond(Response::empty(400));
            continue;
        }
        let mut body = String::new();
        if req.as_reader().read_to_string(&mut body).is_ok() {
            if let Some(v) = validate(&body) {
                let _ = req.respond(reply);
                return Ok(v);
            }
        }
        let _ = req.respond(Response::empty(400));
    }
    Err("Sign-in timed out. Please try again.".into())
}

#[tauri::command]
async fn sign_in(code: String, remember: bool) -> Result<Value, String> {
    if code.len() != 6 || !code.bytes().all(|b| b.is_ascii_digit()) {
        return Err("Invalid pairing code".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let server = Server::http("127.0.0.1:0").map_err(|_| "Cannot start local sign-in")?;
        let port = server.server_addr().to_ip().unwrap().port();
        let nonce = format!("{:032x}", rand::random::<u128>());
        webbrowser::open(&format!(
            "{ORIGIN}/anime-archive/website/pair.html#{port}-{nonce}-{remember}"
        ))
        .map_err(|_| "Cannot open browser")?;
        receive(server, format!("/{nonce}/{code}"))
    })
    .await
    .map_err(|_| "Sign-in interrupted")?
}
fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            sign_in,
            save_session,
            forget_session,
            resume_session
        ])
        .run(tauri::generate_context!())
        .expect("Cannot start Anime Archive");
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn scopes_and_expiry() {
        for (scope, ttl, ok) in [
            (SCOPE, 3600, true),
            ("openid", 3600, false),
            (SCOPE, 0, false),
        ] {
            let body = serde_json::json!({"access_token":"test","scope":scope,"expires_in":ttl});
            assert_eq!(validate(&body.to_string()).is_some(), ok);
        }
    }
}
#[test]
fn local_callback() {
    use std::io::{Read, Write};
    let server = Server::http("127.0.0.1:0").unwrap();
    let addr = server.server_addr().to_ip().unwrap();
    let task = std::thread::spawn(move || receive(server, "/nonce/123456".into()));
    let send = |method: &str, path: &str, origin: &str| {
        let mut client = std::net::TcpStream::connect(addr).unwrap();
        let body =
            serde_json::json!({"scope":SCOPE,"access_token":"test","expires_in":3600}).to_string();
        write!(client,"{method} /nonce/{path} HTTP/1.1\r\nHost: {addr}\r\nOrigin: {origin}\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{body}",body.len()).unwrap();
        let mut out = String::new();
        client.read_to_string(&mut out).unwrap();
        out
    };
    assert!(send("POST", "123456", "https://example.org").contains("403"));
    assert!(send("POST", "123457", ORIGIN).contains("403"));
    assert!(send("OPTIONS", "123456", ORIGIN).contains("204"));
    assert!(send("POST", "123456", ORIGIN).contains("204"));
    assert_eq!(task.join().unwrap().unwrap()["access_token"], "test");
}

use hmac::{Hmac, KeyInit, Mac};
use sha2::Sha256;
use std::time::{SystemTime, UNIX_EPOCH};
use windows_sys::Win32::Security::Credentials::*;
fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs()
}
fn target() -> Vec<u16> {
    let name = if cfg!(test) {
        "AnimeArchive.Test.Session.v21"
    } else {
        "AnimeArchive.Windows.Google.v1"
    };
    name.encode_utf16().chain([0]).collect()
}

#[tauri::command]
fn forget_session() -> Result<(), String> {
    if unsafe { CredDeleteW(target().as_ptr(), CRED_TYPE_GENERIC, 0) } == 0
        && std::io::Error::last_os_error().raw_os_error() != Some(1168)
    {
        return Err("Could not remove saved Windows sign-in".into());
    }
    Ok(())
}
fn read_session() -> Result<Value, String> {
    let mut ptr = std::ptr::null_mut();
    unsafe {
        if CredReadW(target().as_ptr(), CRED_TYPE_GENERIC, 0, &mut ptr) == 0 {
            return Err("No saved sign-in".into());
        }
        let data = if (*ptr).CredentialBlobSize > 0 {
            serde_json::from_slice(std::slice::from_raw_parts(
                (*ptr).CredentialBlob,
                (*ptr).CredentialBlobSize as usize,
            ))
            .ok()
        } else {
            None
        };
        CredFree(ptr.cast());
        data.ok_or_else(|| "Invalid Windows sign-in".into())
    }
}
#[tauri::command]
fn save_session(sub: String, token: String, expires: u64, pair: String) -> Result<(), String> {
    let key = if pair.is_empty() {
        let old = read_session()?;
        if old["sub"] != sub {
            return Err("Account changed".into());
        }
        old["key"].as_str().unwrap_or("").to_owned()
    } else {
        pair
    };
    if key.len() != 64
        || !key.bytes().all(|c| c.is_ascii_hexdigit())
        || sub.is_empty()
        || token.is_empty()
        || expires > 86400
    {
        return Err("Pair again to remember this PC".into());
    }
    let mut bytes = serde_json::json!({"key":key,"sub":sub,"token":token,"until":now()+expires})
        .to_string()
        .into_bytes();
    let mut name = target();
    let mut cred: CREDENTIALW = unsafe { std::mem::zeroed() };
    cred.TargetName = name.as_mut_ptr();
    cred.Type = CRED_TYPE_GENERIC;
    cred.Persist = CRED_PERSIST_LOCAL_MACHINE;
    cred.CredentialBlobSize = bytes.len() as u32;
    cred.CredentialBlob = bytes.as_mut_ptr();
    if unsafe { CredWriteW(&cred, 0) } == 0 {
        return Err("Windows could not remember this session".into());
    }
    Ok(())
}
fn proof(key: &str, challenge: &str) -> String {
    let mut mac = Hmac::<Sha256>::new_from_slice(key.as_bytes()).unwrap();
    mac.update(challenge.as_bytes());
    mac.finalize()
        .into_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}
#[tauri::command]
async fn resume_session(sub: String, force: bool) -> Result<Value, String> {
    let data = read_session()?;
    if data["sub"] != sub {
        return Err("Account changed".into());
    }
    let left = data["until"]
        .as_u64()
        .unwrap_or_default()
        .saturating_sub(now());
    if !force && left > 90 {
        return Ok(
            serde_json::json!({"access_token":data["token"],"expires_in":left,"cached":true}),
        );
    }
    tauri::async_runtime::spawn_blocking(move || {
        let server = Server::http("127.0.0.1:0").map_err(|_| "Cannot start local sign-in")?;
        let port = server.server_addr().to_ip().unwrap().port();
        let nonce = format!("{:032x}", rand::random::<u128>());
        let challenge = format!("{port}-{nonce}-{}", now());
        let sig = proof(data["key"].as_str().ok_or("Missing pairing")?, &challenge);
        webbrowser::open(&format!(
            "{ORIGIN}/anime-archive/website/pair.html#resume-{challenge}-{sig}"
        ))
        .map_err(|_| "Cannot open browser")?;
        let r = receive(server, format!("/{nonce}/resume"))?;
        if r["access_token"] == "declined" {
            return Err("Google requires confirmation".into());
        }
        Ok(r)
    })
    .await
    .map_err(|_| "Reconnect interrupted")?
}
#[test]
fn session_roundtrip() {
    save_session("sample".into(), "fake".into(), 3600, "a".repeat(64)).unwrap();
    assert_eq!(read_session().unwrap()["token"], "fake");
    assert!(save_session("other".into(), "fake".into(), 3600, String::new()).is_err());
    forget_session().unwrap();
    assert!(read_session().is_err());
}
