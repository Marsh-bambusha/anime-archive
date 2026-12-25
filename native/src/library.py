"""Offline records and the website's per-writer Drive protocol."""
import json
import sqlite3
import threading
import uuid
from pathlib import Path
import httpx

DRIVE = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FILE = "anime-archive-v1.json"
SCOPE = "https://www.googleapis.com/auth/drive.appdata"
GUEST = "guest"


def uid():
    return str(uuid.uuid4())


def validate(row):
    key, n, value = row
    if not isinstance(key, str) or type(n) is not int or not 0 < n < 2**53:
        raise ValueError("Invalid change")
    if not key:
        if not isinstance(value, list) or not all(isinstance(k, str) for k in value):
            raise ValueError("Invalid order")
    elif value is not None:
        if not isinstance(value, dict) or value.get("id") != key or not str(value.get("title") or "").strip():
            raise ValueError("Invalid title")
    return key, n, value


class Drive:
    def __init__(self, token):
        self.http = httpx.Client(headers={"Authorization": "Bearer "+token}, timeout=24)
        self.owner = self.get("https://www.googleapis.com/oauth2/v3/userinfo")["sub"]
        if not self.owner or self.owner == GUEST:
            raise ValueError("Missing account")
        self.cache = {}

    def get(self, url, **params):
        return self.http.get(url, params=params).raise_for_status().json()

    def files(self):
        params = dict(spaces="appDataFolder", q=f"trashed = false and name = '{FILE}'",
                      fields="nextPageToken,files(id,version)", pageSize=100)
        result = {}
        while True:
            page = self.get(DRIVE, **params)
            for item in page["files"]:
                fid = item["id"]
                key = (fid, item["version"])
                data = self.cache.get(key) or self.get(DRIVE+"/"+fid, alt="media")
                if data["schema"] != 1 or data["owner"] != self.owner or not data["writer"]:
                    raise ValueError("Unexpected Drive file")
                result[key] = data
            if not page.get("nextPageToken"):
                self.cache = result
                return [(key[0], data) for key, data in result.items()]
            params["pageToken"] = page["nextPageToken"]

    def put(self, fid, data):
        if fid:
            self.http.patch(UPLOAD+"/"+fid, params={"uploadType":"media"}, json=data).raise_for_status()
        else:
            boundary = uid()
            meta = dict(name=FILE, parents=["appDataFolder"], mimeType="application/json")
            part = "--"+boundary+"\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            body = part+json.dumps(meta)+"\r\n"+part+json.dumps(data)+"\r\n--"+boundary+"--\r\n"
            self.http.post(UPLOAD, params={"uploadType":"multipart"}, content=body.encode(),
                           headers={"Content-Type":"multipart/related; boundary="+boundary}).raise_for_status()


class Library:
    def __init__(self, folder, owner=GUEST):
        self.owner = owner
        self.lock = threading.RLock()
        self.sync_lock = threading.Lock()
        self.db = sqlite3.connect(Path(folder)/"archive.sqlite3", check_same_thread=False, timeout=10)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS library(owner TEXT PRIMARY KEY, data TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS recovery(owner TEXT, data TEXT)")
            self.db.execute("INSERT OR IGNORE INTO library VALUES(?,?)",
                            (owner, json.dumps(dict(writer=uid(), rows={}, pending={}))))
        self.reload()

    def reload(self):
        self.raw = self.db.execute("SELECT data FROM library WHERE owner=?", (self.owner,)).fetchone()[0]
        self.data = json.loads(self.raw)

    def commit(self, data):
        encoded = json.dumps(data, separators=(",",":"))
        with self.db:
            if not self.db.execute("UPDATE library SET data=? WHERE owner=? AND data=?",
                                   (encoded, self.owner, self.raw)).rowcount:
                self.reload()
                raise ValueError("Library changed in another window. Retry.")
            self.db.execute("INSERT INTO recovery VALUES(?,?)",(self.owner,self.raw))
            self.db.execute("DELETE FROM recovery WHERE owner=? AND rowid NOT IN (SELECT rowid FROM recovery WHERE owner=? ORDER BY rowid DESC LIMIT 4)",(self.owner,self.owner))
        self.data, self.raw = data, encoded

    def items(self):
        with self.lock:
            rows = self.data["rows"]
            order = rows.get("", [0,"",[]])[2]
            return [rows[k][2] for k in dict.fromkeys(order+sorted(rows)) if k and k in rows and rows[k][2]]

    def edit(self, changes):
        with self.lock:
            data = json.loads(self.raw)
            rows = data["rows"]
            n = max((row[0] for row in rows.values()), default=0)+1
            order = [a["id"] for a in self.items()]
            updates = dict(changes)
            for key, value in changes.items():
                if not key:
                    raise ValueError("Missing title id")
                if value is None and key in order:
                    order.remove(key)
                elif value and key not in order:
                    order.insert(0,key)
            if order != [a["id"] for a in self.items()]:
                updates[""] = order
            for k,v in updates.items():
                validate([k,n,v])
                if self.owner != GUEST:
                    data["pending"].setdefault(k,rows.get(k,[0,"",None])[:2])
                rows[k] = [n,data["writer"],v]
            self.commit(data)

    def merge(self, items):
        if not isinstance(items,list):
            raise ValueError("Choose an Anime Archive JSON array")
        with self.lock:
            titles = {a["title"].strip().casefold() for a in self.items()}
            fresh = {}
            for a in items:
                title = a["title"].strip()
                if not title or title.casefold() in titles:
                    continue
                titles.add(title.casefold())
                k = a.get("id") or uid()
                if k in fresh or k in self.data["rows"]:
                    k = uid()
                fresh[k] = dict(a,id=k,title=title)
            if fresh:
                self.edit(fresh)
            return len(fresh)

    def sync(self, drive):
        if self.owner == GUEST or self.owner != drive.owner:
            raise ValueError("Account mismatch")
        with self.sync_lock:
            files = drive.files()
            remote, own, fid = {}, {}, None
            writer = self.data["writer"]
            for file_id, doc in files:
                w = doc["writer"]
                if w == writer:
                    fid = file_id
                for row in doc["rows"]:
                    k,n,v = validate(row)
                    if w == writer and n > own.get(k,[None,0])[1]:
                        own[k] = row
                    if [n,w] > remote.get(k,[0,""])[:2]:
                        remote[k] = [n,w,v]
            with self.lock:
                data = json.loads(self.raw)
                pending, rows = data["pending"], data["rows"]
                for k,r in remote.items():
                    if k not in pending and r[:2] > rows.get(k,[0,""])[:2]:
                        rows[k] = r
                clock = max((r[0] for r in list(remote.values())+list(rows.values())),default=0)+1
                for k,base in pending.items():
                    v = rows[k][2]
                    if k in remote and remote[k][:2] > base and remote[k][2] != v:
                        if k:
                            # Keep both versions when offline edits overlap.
                            if v is not None:
                                duplicate = uid()
                                copy = dict(v,id=duplicate,title=v["title"]+" (offline copy)")
                                rows[duplicate] = [clock,writer,copy]
                                own[duplicate] = [duplicate,clock,copy]
                            rows[k] = remote[k]
                            continue
                        v = list(dict.fromkeys(v+remote[k][2]))
                    rows[k] = [clock,writer,v]
                    own[k] = [k,clock,v]
                if pending:
                    drive.put(fid,dict(schema=1,owner=self.owner,writer=writer,rows=list(own.values())))
                    pending.clear()
                if data != self.data:
                    self.commit(data)
