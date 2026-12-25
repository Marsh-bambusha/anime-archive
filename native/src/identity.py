"""Google OAuth for installed applications. Tokens never enter library files."""
import base64
import hashlib
import http.server
import os
import secrets
import socket
import struct
import time
import urllib.parse as url
import httpx
from library import SCOPE

CLIENT = "279539530414-e6g4cnj5jd4i6me63mtb9e2i2ocg68hs.apps.googleusercontent.com"


def android_token(interactive=True):
    with socket.socket(socket.AF_UNIX) as channel:
        channel.settimeout(180)
        channel.connect("\0anime.archive."+str(os.getpid()))
        _, uid, _ = struct.unpack("3i",channel.getsockopt(socket.SOL_SOCKET,17,12))
        if uid != os.getuid():
            raise PermissionError()
        channel.sendall(b"1" if interactive else b"0")
        token = channel.makefile("rb").readline(8192).decode().strip()
        if not token:
            raise PermissionError()
        return token


def desktop_token(launch):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    result = {}

    class Callback(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            target = url.urlsplit(self.path)
            query = url.parse_qs(target.query)
            if target.path != "/" or query.get("state") != [state]:
                self.send_error(400)
                return
            result.update(query)
            self.send_response(200)
            self.send_header("Content-Type","text/plain")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.end_headers()
            self.wfile.write(b"Return to Anime Archive. You may close this tab.")

    with http.server.HTTPServer(("127.0.0.1",0),Callback) as server:
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}/"
        params = dict(client_id=CLIENT, redirect_uri=redirect, state=state,
                      response_type="code", scope="openid "+SCOPE, prompt="select_account consent",access_type="offline",
                      code_challenge=challenge,code_challenge_method="S256")
        launch("https://accounts.google.com/o/oauth2/v2/auth?"+url.urlencode(params))
        end = time.monotonic()+180
        while not result and time.monotonic()<end:
            server.handle_request()
    if not result.get("code"):
        raise PermissionError()
    data = dict(client_id=CLIENT,code=result["code"][0],code_verifier=verifier,
                grant_type="authorization_code",redirect_uri=redirect)
    if os.environ.get("ANIME_ARCHIVE_DESKTOP_SECRET"):
        data["client_secret"]=os.environ["ANIME_ARCHIVE_DESKTOP_SECRET"]
    response=httpx.post("https://oauth2.googleapis.com/token",data=data,timeout=20)
    reply=response.raise_for_status().json()
    return reply["access_token"],reply.get("refresh_token")


def renew(refresh):
    data=dict(client_id=CLIENT,refresh_token=refresh,grant_type="refresh_token")
    if os.environ.get("ANIME_ARCHIVE_DESKTOP_SECRET"):
        data["client_secret"]=os.environ["ANIME_ARCHIVE_DESKTOP_SECRET"]
    return httpx.post("https://oauth2.googleapis.com/token",data=data,timeout=20).raise_for_status().json()["access_token"]


def protect(data, decrypt=False):
    # Windows user-scoped DPAPI. No secret or encryption key is bundled.
    import ctypes as ct
    class Blob(ct.Structure):
        _fields_=[("size",ct.c_uint32),("data",ct.c_void_p)]
    raw=ct.create_string_buffer(data)
    src=Blob(len(data),ct.addressof(raw))
    out=Blob()
    crypt=ct.windll.crypt32
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not fn(ct.byref(src),None,None,None,None,1,ct.byref(out)):
        raise ct.WinError()
    try:
        return ct.string_at(out.data,out.size)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(out.data))
