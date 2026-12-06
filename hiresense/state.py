"""SQLite-backed session state, approvals, idempotency and traces.

State survives process restarts and lives between human actions (clarify / approve / refine).
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, version INTEGER, status TEXT, data TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS approvals (token TEXT PRIMARY KEY, session_id TEXT, kind TEXT, payload_hash TEXT, used INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS idempotency (key TEXT PRIMARY KEY, session_id TEXT, endpoint TEXT, response TEXT, created REAL);
CREATE TABLE IF NOT EXISTS traces (session_id TEXT, seq INTEGER, event TEXT, PRIMARY KEY(session_id, seq));
CREATE TABLE IF NOT EXISTS saved_shortlists (session_id TEXT PRIMARY KEY, payload TEXT, token TEXT, saved REAL);
"""


def payload_hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


class StateStore:
    def __init__(self, path: Path | str = DB_PATH):
        self.path = str(path)
        self._lock = threading.RLock()
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.execute("PRAGMA journal_mode=WAL")
        return c

    # ---------------- sessions
    def create(self, data: dict) -> str:
        sid = "s_" + secrets.token_hex(6)
        now = time.time()
        with self._lock, self._conn() as c:
            c.execute("INSERT INTO sessions VALUES (?,?,?,?,?,?)", (sid, 1, data.get("status", "CREATED"), json.dumps(data), now, now))
        return sid

    def load(self, sid: str) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT version, data FROM sessions WHERE id=?", (sid,)).fetchone()
        if not r:
            return None
        d = json.loads(r[1])
        d["_version"] = r[0]
        return d

    def save(self, sid: str, data: dict, expected_version: int | None = None) -> int:
        """Optimistic concurrency: refuse to overwrite a newer version."""
        data = {k: v for k, v in data.items() if k != "_version"}
        with self._lock, self._conn() as c:
            cur = c.execute("SELECT version FROM sessions WHERE id=?", (sid,)).fetchone()
            if cur is None:
                raise KeyError(sid)
            if expected_version is not None and cur[0] != expected_version:
                raise RuntimeError(f"version conflict: expected {expected_version}, found {cur[0]}")
            nv = cur[0] + 1
            c.execute("UPDATE sessions SET version=?, status=?, data=?, updated=? WHERE id=?",
                      (nv, data.get("status"), json.dumps(data, default=str), time.time(), sid))
        return nv

    # ---------------- approvals (the human gate)
    def issue_approval(self, sid: str, kind: str, payload) -> str:
        token = "apv_" + secrets.token_hex(10)
        with self._lock, self._conn() as c:
            c.execute("INSERT INTO approvals VALUES (?,?,?,?,0,?)", (token, sid, kind, payload_hash(payload), time.time()))
        return token

    def consume_approval(self, token: str, sid: str, kind: str, payload) -> tuple[bool, str]:
        with self._lock, self._conn() as c:
            r = c.execute("SELECT session_id, kind, payload_hash, used FROM approvals WHERE token=?", (token or "",)).fetchone()
            if not r:
                return False, "unknown approval token"
            if r[0] != sid or r[1] != kind:
                return False, "token does not belong to this session/action"
            if r[3]:
                return False, "token already used"
            if r[2] != payload_hash(payload):
                return False, "payload changed after approval"
            c.execute("UPDATE approvals SET used=1 WHERE token=?", (token,))
        return True, "ok"

    def save_shortlist(self, sid: str, payload, token: str):
        with self._lock, self._conn() as c:
            c.execute("INSERT OR REPLACE INTO saved_shortlists VALUES (?,?,?,?)", (sid, json.dumps(payload, default=str), token, time.time()))

    def get_saved(self, sid: str):
        with self._conn() as c:
            r = c.execute("SELECT payload FROM saved_shortlists WHERE session_id=?", (sid,)).fetchone()
        return json.loads(r[0]) if r else None

    # ---------------- idempotency
    def idem_get(self, key: str):
        if not key:
            return None
        with self._conn() as c:
            r = c.execute("SELECT response FROM idempotency WHERE key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else None

    def idem_put(self, key: str, sid: str, endpoint: str, response):
        if not key:
            return
        with self._lock, self._conn() as c:
            c.execute("INSERT OR IGNORE INTO idempotency VALUES (?,?,?,?,?)", (key, sid, endpoint, json.dumps(response, default=str), time.time()))

    # ---------------- traces
    def append_trace(self, sid: str, events: list[dict]):
        if not events:
            return
        with self._lock, self._conn() as c:
            n = c.execute("SELECT COALESCE(MAX(seq), -1) FROM traces WHERE session_id=?", (sid,)).fetchone()[0]
            for i, e in enumerate(events):
                c.execute("INSERT INTO traces VALUES (?,?,?)", (sid, n + 1 + i, json.dumps(e, default=str)))

    def trace(self, sid: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute("SELECT event FROM traces WHERE session_id=? ORDER BY seq", (sid,)).fetchall()
        return [json.loads(r[0]) for r in rows]
