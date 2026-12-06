"""Encrypted server-side provider credential vault.

The encryption key lives in a separate mode-0600 file under the private state
directory. API keys never enter browser responses or Git-tracked configuration.
"""
from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from .providers import ProviderConfig


_PROVIDER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_PROTOCOLS = {"auto", "ollama", "openai", "anthropic", "gemini"}


class ProviderVault:
    def __init__(self, database: str | Path, key_file: str | Path):
        self.database = str(database)
        self.key_file = Path(key_file)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self.key_file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._fernet = Fernet(self._load_or_create_key())
        self.initialize()

    def _has_encrypted_profiles(self) -> bool:
        if not Path(self.database).is_file():
            return False
        db = self.connect()
        try:
            table = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_profiles'"
            ).fetchone()
            if not table:
                return False
            row = db.execute(
                "SELECT 1 FROM provider_profiles WHERE length(api_key_encrypted)>0 LIMIT 1"
            ).fetchone()
            return row is not None
        finally:
            db.close()

    def _load_or_create_key(self) -> bytes:
        if not self.key_file.exists() and self._has_encrypted_profiles():
            raise RuntimeError("Provider vault key hilang sementara credential terenkripsi masih ada. Pulihkan key dari backup aman.")
        try:
            fd = os.open(self.key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            key = self.key_file.read_bytes()
            try:
                Fernet(key)
            except (ValueError, TypeError):
                raise RuntimeError("Provider vault key file is invalid; restore it from a protected backup.") from None
            if os.name == "posix":
                os.chmod(self.key_file, 0o600)
            return key
        else:
            key = Fernet.generate_key()
            with os.fdopen(fd, "wb") as handle:
                handle.write(key)
                handle.flush()
                os.fsync(handle.fileno())
            return key

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def initialize(self) -> None:
        db = self.connect()
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""
                CREATE TABLE IF NOT EXISTS provider_profiles (
                    provider_id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    protocol TEXT NOT NULL,
                    base_url TEXT NOT NULL,
                    api_key_encrypted BLOB NOT NULL DEFAULT X'',
                    timeout REAL NOT NULL DEFAULT 30,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.commit()
        finally:
            db.close()

    def save(self, provider_id: str, label: str, protocol: str, base_url: str,
             api_key: str = "", timeout: float = 30, enabled: bool = True) -> dict[str, Any]:
        provider_id = str(provider_id or "").strip()
        label = str(label or provider_id).strip()
        protocol = str(protocol or "auto").strip().lower()
        base_url = str(base_url or "").strip().rstrip("/")
        api_key = str(api_key or "")
        if not _PROVIDER_ID.fullmatch(provider_id):
            raise ValueError("Provider ID hanya boleh berisi huruf, angka, titik, garis bawah, dan tanda hubung.")
        if not label or len(label) > 100:
            raise ValueError("Nama provider wajib diisi (maksimal 100 karakter).")
        if protocol not in _PROTOCOLS:
            raise ValueError("Protocol provider tidak didukung.")
        if len(api_key) > 10000:
            raise ValueError("API key terlalu panjang.")
        config = ProviderConfig(provider_id, base_url, api_key, float(timeout), protocol)
        if not isinstance(enabled, bool):
            raise ValueError("Status enabled harus boolean.")

        db = self.connect()
        try:
            old = db.execute("SELECT api_key_encrypted,created_at FROM provider_profiles WHERE provider_id=?",
                             (provider_id,)).fetchone()
            encrypted = self._fernet.encrypt(api_key.encode("utf-8")) if api_key else (
                old["api_key_encrypted"] if old else b""
            )
            db.execute("""
                INSERT INTO provider_profiles
                    (provider_id,label,protocol,base_url,api_key_encrypted,timeout,enabled,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,COALESCE(?,CURRENT_TIMESTAMP),CURRENT_TIMESTAMP)
                ON CONFLICT(provider_id) DO UPDATE SET
                    label=excluded.label, protocol=excluded.protocol, base_url=excluded.base_url,
                    api_key_encrypted=excluded.api_key_encrypted, timeout=excluded.timeout,
                    enabled=excluded.enabled, updated_at=CURRENT_TIMESTAMP
            """, (provider_id, label, protocol, config.base_url, encrypted, config.timeout,
                  int(enabled), old["created_at"] if old else None))
            db.commit()
        finally:
            db.close()
        return self.get_public(provider_id)

    def get_public(self, provider_id: str) -> dict[str, Any]:
        db = self.connect()
        try:
            row = db.execute("""
                SELECT provider_id,label,protocol,base_url,api_key_encrypted,timeout,enabled,
                       created_at,updated_at
                FROM provider_profiles WHERE provider_id=?
            """, (provider_id,)).fetchone()
            if row is None:
                raise LookupError("Provider profile tidak ditemukan.")
            result = dict(row)
            result["has_api_key"] = bool(result.pop("api_key_encrypted"))
            result["enabled"] = bool(result["enabled"])
            return result
        finally:
            db.close()

    def list_public(self) -> list[dict[str, Any]]:
        db = self.connect()
        try:
            rows = db.execute("""
                SELECT provider_id,label,protocol,base_url,api_key_encrypted,timeout,enabled,
                       created_at,updated_at
                FROM provider_profiles ORDER BY label COLLATE NOCASE
            """).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["has_api_key"] = bool(item.pop("api_key_encrypted"))
                item["enabled"] = bool(item["enabled"])
                result.append(item)
            return result
        finally:
            db.close()

    def get_config(self, provider_id: str) -> ProviderConfig:
        db = self.connect()
        try:
            row = db.execute("""
                SELECT provider_id,protocol,base_url,api_key_encrypted,timeout,enabled
                FROM provider_profiles WHERE provider_id=?
            """, (provider_id,)).fetchone()
            if row is None:
                raise LookupError("Provider profile tidak ditemukan.")
            encrypted = bytes(row["api_key_encrypted"] or b"")
            try:
                api_key = self._fernet.decrypt(encrypted).decode("utf-8") if encrypted else ""
            except (InvalidToken, UnicodeDecodeError):
                raise RuntimeError("Credential provider tidak dapat didekripsi; periksa file kunci vault.") from None
            return ProviderConfig(row["provider_id"], row["base_url"], api_key,
                                  float(row["timeout"]), row["protocol"])
        finally:
            db.close()

    def configs(self) -> list[ProviderConfig]:
        db = self.connect()
        try:
            ids = [row["provider_id"] for row in db.execute(
                "SELECT provider_id FROM provider_profiles WHERE enabled=1 ORDER BY provider_id"
            ).fetchall()]
        finally:
            db.close()
        return [self.get_config(provider_id) for provider_id in ids]

    def delete(self, provider_id: str) -> bool:
        db = self.connect()
        try:
            cur = db.execute("DELETE FROM provider_profiles WHERE provider_id=?", (provider_id,))
            db.commit()
            return cur.rowcount == 1
        finally:
            db.close()
