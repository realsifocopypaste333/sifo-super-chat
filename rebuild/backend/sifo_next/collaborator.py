"""Durable multi-model collaborator orchestration.

Workers are cooperative: pause/stop is checked between provider calls. An in-flight
provider request is not falsely reported as interrupted.
"""
from __future__ import annotations

import json
import re
import os
import socket
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Callable

from .storage import Store


class Collaborator:
    def __init__(self, database: str | Path,
                 chat: Callable[[str, list[dict[str, str]]], str]):
        self.database = str(database)
        self.store = Store(database)
        self.chat = chat
        self._threads: dict[str, threading.Thread] = {}
        self._lock = threading.RLock()
        self._init_schema()

    def _init_schema(self) -> None:
        with self.store.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS collaborator_sessions (
                    id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, topic TEXT NOT NULL,
                    participants TEXT NOT NULL, rounds INTEGER NOT NULL,
                    status TEXT NOT NULL, transcript TEXT NOT NULL DEFAULT '[]',
                    synthesis TEXT NOT NULL DEFAULT '', consensus INTEGER NOT NULL DEFAULT 0,
                    synthesis_mode TEXT NOT NULL DEFAULT 'none', error TEXT NOT NULL DEFAULT '',
                    worker_pid INTEGER, worker_host TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            columns = {row["name"] for row in db.execute("PRAGMA table_info(collaborator_sessions)")}
            if "consensus" not in columns:
                db.execute("ALTER TABLE collaborator_sessions ADD COLUMN consensus INTEGER NOT NULL DEFAULT 0")
            if "synthesis_mode" not in columns:
                db.execute("ALTER TABLE collaborator_sessions ADD COLUMN synthesis_mode TEXT NOT NULL DEFAULT 'none'")
            if "worker_pid" not in columns:
                db.execute("ALTER TABLE collaborator_sessions ADD COLUMN worker_pid INTEGER")
            if "worker_host" not in columns:
                db.execute("ALTER TABLE collaborator_sessions ADD COLUMN worker_host TEXT NOT NULL DEFAULT ''")
            stale = db.execute(
                "SELECT id,worker_pid,worker_host FROM collaborator_sessions WHERE status IN ('running','queued','stopping')"
            ).fetchall()
            for session in stale:
                if session["worker_host"] == socket.gethostname() and session["worker_pid"]:
                    try:
                        os.kill(int(session["worker_pid"]), 0)
                    except ProcessLookupError:
                        db.execute("UPDATE collaborator_sessions SET status='interrupted',updated_at=CURRENT_TIMESTAMP WHERE id=?",
                                   (session["id"],))
                    except PermissionError:
                        pass

    def start(self, owner_id: str, topic: str, participants: list[dict[str, str]],
              rounds: int = 2) -> str:
        if not str(owner_id).strip() or not isinstance(topic, str) or not topic.strip():
            raise ValueError("Pemilik dan topik wajib diisi.")
        if len(topic) > 12000:
            raise ValueError("Topik maksimal 12.000 karakter.")
        if not isinstance(participants, list) or len(participants) < 2:
            raise ValueError("AI Collaborator membutuhkan minimal dua peserta.")
        if len(participants) > 8:
            raise ValueError("Maksimal delapan peserta.")
        normalized = []
        seen = set()
        for item in participants:
            if not isinstance(item, dict) or not item.get("model") or not item.get("provider"):
                raise ValueError("Setiap peserta harus memiliki provider dan model.")
            if not isinstance(item["provider"], str) or not isinstance(item["model"], str):
                raise ValueError("Provider dan model peserta harus berupa teks.")
            if len(item["provider"]) > 64 or len(item["model"]) > 256:
                raise ValueError("Nama provider atau model terlalu panjang.")
            key = (item["provider"].strip(), item["model"].strip())
            if not key[0] or not key[1]:
                raise ValueError("Provider dan model tidak boleh kosong.")
            if key in seen:
                raise ValueError("Peserta AI tidak boleh duplikat.")
            seen.add(key)
            normalized.append({"provider": key[0], "model": key[1]})
        if not isinstance(rounds, int) or not 1 <= rounds <= 10:
            raise ValueError("Jumlah ronde harus antara 1 dan 10.")
        session_id = uuid.uuid4().hex
        with self.store.connection() as db:
            db.execute(
                """INSERT INTO collaborator_sessions
                   (id,owner_id,topic,participants,rounds,status,worker_pid,worker_host)
                   VALUES(?,?,?,?,?,'queued',?,?)""",
                (session_id, str(owner_id), topic.strip(), json.dumps(normalized), rounds,
                 os.getpid(), socket.gethostname()),
            )
        thread = threading.Thread(target=self._run, args=(session_id,), daemon=True,
                                  name=f"sifo-collab-{session_id[:10]}")
        with self._lock:
            self._threads[session_id] = thread
        thread.start()
        return session_id

    def _read(self, session_id: str):
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM collaborator_sessions WHERE id=?",
                             (session_id,)).fetchone()
            return dict(row) if row else None

    def _update(self, session_id: str, **values) -> None:
        allowed = {"status", "transcript", "synthesis", "consensus", "synthesis_mode", "error"}
        if not values or not set(values).issubset(allowed):
            raise ValueError("Invalid collaborator update.")
        assignments, params = [], []
        for key, value in values.items():
            if key == "transcript":
                value = json.dumps(value, ensure_ascii=False)
            assignments.append(f"{key}=?")
            params.append(value)
        assignments.append("updated_at=CURRENT_TIMESTAMP")
        params.append(session_id)
        with self.store.connection() as db:
            db.execute(f"UPDATE collaborator_sessions SET {','.join(assignments)} WHERE id=?", params)

    def _control(self, owner_id: str, session_id: str, target: str) -> dict:
        with self.store.connection() as db:
            row = db.execute("SELECT status FROM collaborator_sessions WHERE id=? AND owner_id=?",
                             (session_id, str(owner_id))).fetchone()
            if row is None:
                raise LookupError("Sesi tidak ditemukan.")
            current = row["status"]
            transitions = {
                "pause": {"running": "paused", "queued": "paused"},
                "resume": {"paused": "running"},
                "stop": {"queued": "stopping", "running": "stopping", "paused": "stopped", "interrupted": "stopped"},
            }
            if current not in transitions[target]:
                raise ValueError(f"Sesi berstatus {current}; perintah {target} tidak berlaku.")
            new_status = transitions[target][current]
            db.execute("UPDATE collaborator_sessions SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                       (new_status, session_id))
        return self.get(owner_id, session_id)

    def pause(self, owner_id: str, session_id: str) -> dict:
        return self._control(owner_id, session_id, "pause")

    def resume(self, owner_id: str, session_id: str) -> dict:
        with self.store.connection() as db:
            row = db.execute("SELECT status FROM collaborator_sessions WHERE id=? AND owner_id=?",
                             (session_id, str(owner_id))).fetchone()
            if row is None:
                raise LookupError("Sesi tidak ditemukan.")
            if row["status"] not in {"paused", "interrupted"}:
                raise ValueError(f"Sesi berstatus {row['status']}; tidak dapat dilanjutkan.")
            db.execute(
                "UPDATE collaborator_sessions SET status='running',worker_pid=?,worker_host=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (os.getpid(), socket.gethostname(), session_id),
            )
        with self._lock:
            thread = self._threads.get(session_id)
            if thread is None or not thread.is_alive():
                thread = threading.Thread(target=self._run, args=(session_id,), daemon=True,
                                          name=f"sifo-collab-resume-{session_id[:10]}")
                self._threads[session_id] = thread
                thread.start()
        return self.get(owner_id, session_id)

    def stop(self, owner_id: str, session_id: str) -> dict:
        return self._control(owner_id, session_id, "stop")

    def list_sessions(self, owner_id: str, limit: int = 30) -> list[dict]:
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT id,topic,rounds,status,consensus,synthesis_mode,created_at,updated_at "
                "FROM collaborator_sessions WHERE owner_id=? ORDER BY updated_at DESC LIMIT ?",
                (str(owner_id), max(1, min(int(limit), 100))),
            ).fetchall()
            return [{**dict(item), "consensus": bool(item["consensus"])} for item in rows]

    def get(self, owner_id: str, session_id: str) -> dict:
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM collaborator_sessions WHERE id=? AND owner_id=?",
                             (session_id, str(owner_id))).fetchone()
            if row is None:
                raise LookupError("Sesi tidak ditemukan.")
            result = dict(row)
            result["participants"] = json.loads(result["participants"])
            result["transcript"] = json.loads(result["transcript"])
            result["consensus"] = bool(result["consensus"])
            return result

    def _wait_control(self, session_id: str) -> str:
        while True:
            row = self._read(session_id)
            if row is None:
                return "stopped"
            status = row["status"]
            if status in {"stopping", "stopped"}:
                return "stopped"
            if status != "paused":
                return "running"
            threading.Event().wait(0.15)

    def _run(self, session_id: str) -> None:
        row = self._read(session_id)
        if row is None:
            return
        transcript = json.loads(row["transcript"])
        participants = json.loads(row["participants"])
        try:
            # A queued worker claims the session atomically. A pause/stop sent
            # before the thread starts is therefore never overwritten.
            with self.store.connection() as db:
                db.execute(
                    "UPDATE collaborator_sessions SET status='running',worker_pid=?,worker_host=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND status IN ('queued','running','interrupted')",
                    (os.getpid(), socket.gethostname(), session_id),
                )
            consensus = False
            for round_no in range(1, row["rounds"] + 1):
                for participant in participants:
                    already_done = any(
                        item.get("round") == round_no and item.get("provider") == participant["provider"]
                        and item.get("model") == participant["model"] for item in transcript
                    )
                    if already_done:
                        continue
                    if self._wait_control(session_id) == "stopped":
                        self._update(session_id, status="stopped", transcript=transcript)
                        return
                    provider, model = participant["provider"], participant["model"]
                    prompt = [
                        {"role": "system", "content": "You are an independent member of a multi-model problem-solving panel. Analyze the issue, critique prior reasoning, and propose evidence-based improvements. End with exactly one line: VERDICT: AGREE or VERDICT: DISAGREE. AGREE only if the best current solution is sound and you have no material objection."},
                        {"role": "user", "content": f"Problem: {row['topic']}\nRound: {round_no}\nPrevious discussion:\n" +
                         "\n\n".join(f"{x['provider']}::{x['model']}: {x['content']}" for x in transcript)},
                    ]
                    try:
                        content = self.chat(f"{provider}::{model}", prompt)
                        transcript.append({"provider": provider, "model": model,
                                           "round": round_no, "content": content,
                                           "status": "ok"})
                    except Exception as exc:
                        transcript.append({"provider": provider, "model": model,
                                           "round": round_no, "content": "",
                                           "status": "failed", "error": type(exc).__name__})
                    self._update(session_id, transcript=transcript)
                    if self._wait_control(session_id) == "stopped":
                        self._update(session_id, status="stopped", transcript=transcript)
                        return
                round_entries = [item for item in transcript if item["round"] == round_no]
                consensus = (
                    len(round_entries) == len(participants)
                    and all(item["status"] == "ok" and
                            re.search(r"(?im)^\s*VERDICT\s*:\s*AGREE\s*$", item["content"])
                            for item in round_entries)
                )
                if consensus:
                    break
            successful = [item for item in transcript if item["status"] == "ok"]
            if len(successful) < 2:
                self._update(session_id, status="failed", transcript=transcript,
                             error="Kurang dari dua model berhasil merespons.")
                return
            if self._wait_control(session_id) == "stopped":
                self._update(session_id, status="stopped", transcript=transcript)
                return
            discussion = "\n\n".join(
                f"{item['provider']}::{item['model']} (ronde {item['round']}):\n{item['content']}"
                for item in successful
            )
            moderator = participants[0]
            try:
                synthesis = self.chat(
                    f"{moderator['provider']}::{moderator['model']}",
                    [
                        {"role": "system", "content": "You are the neutral moderator. Produce a concise final solution, list remaining caveats, and distinguish agreement from disagreement. Do not claim consensus unless every participant explicitly voted AGREE."},
                        {"role": "user", "content": f"Problem: {row['topic']}\nUnanimous explicit consensus: {consensus}\nDiscussion:\n{discussion}"},
                    ],
                )
                synthesis_mode = "moderator"
            except Exception:
                synthesis = "Moderator synthesis unavailable; this is a transcript summary, not a consensus claim.\n\n" + discussion
                synthesis_mode = "fallback"
            if self._wait_control(session_id) == "stopped":
                self._update(session_id, status="stopped", transcript=transcript)
                return
            self._update(session_id, status="completed", transcript=transcript,
                         synthesis=synthesis, consensus=int(consensus),
                         synthesis_mode=synthesis_mode)
        except Exception as exc:
            self._update(session_id, status="failed", transcript=transcript,
                         error=type(exc).__name__)
        finally:
            with self._lock:
                self._threads.pop(session_id, None)
