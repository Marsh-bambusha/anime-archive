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
async fn sign_in(code: String) -> Result<Value, String> {
    if code.len() != 6 || !code.bytes().all(|b| b.is_ascii_digit()) {
        return Err("Invalid pairing code".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let server = Server::http("127.0.0.1:0").map_err(|_| "Cannot start local sign-in")?;
        let port = server.server_addr().to_ip().unwrap().port();
        let nonce = format!("{:032x}", rand::random::<u128>());
        webbrowser::open(&format!(
            "{ORIGIN}/anime-archive/website/pair.html#{port}-{nonce}"
        ))
        .map_err(|_| "Cannot open browser")?;
        receive(server, format!("/{nonce}/{code}"))
    })
    .await
    .map_err(|_| "Sign-in interrupted")?
}
fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![sign_in])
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
