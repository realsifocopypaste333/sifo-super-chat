# -*- coding: utf-8 -*-
"""Read-only native LSP bridge for SIFO's chat and AI Collaborator tools.

The bridge uses the Language Server Protocol over stdio and the Python standard
library only. It starts a configured server for one request, never installs
language servers, never applies workspace edits, and restricts files to the
SIFO project source tree.
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import signal
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlparse
from django.conf import settings


MAX_DOCUMENT_BYTES = 1_500_000
MAX_MESSAGE_BYTES = 8 * 1024 * 1024
MAX_RESULT_CHARS = 16_000
MAX_SYMBOL_RESULTS = 80
DEFAULT_REQUEST_TIMEOUT = 8.0
DIAGNOSTIC_WAIT_SECONDS = 4.0

_BLOCKED_PARTS = {
    ".git", ".hg", ".svn", "venv", ".venv", "__pycache__",
    "node_modules", "vaults", "models", "uploads", "media",
    "dist", "build", "coverage", ".tox",
}
_BLOCKED_FILES = {
    ".env", ".secret_key", "brain.db", "brain.db-wal", "brain.db-shm",
    "db.sqlite3", "db.sqlite3-wal", "db.sqlite3-shm",
}

# Candidates are checked with shutil.which. Nothing is installed automatically.
# More than one candidate may support the same language; the first available wins.
_CANDIDATES = {
    ".py": [
        ("basedpyright", ["basedpyright-langserver", "--stdio"], "python"),
        ("pyright", ["pyright-langserver", "--stdio"], "python"),
        ("pylsp", ["pylsp"], "python"),
    ],
    ".pyi": [
        ("basedpyright", ["basedpyright-langserver", "--stdio"], "python"),
        ("pyright", ["pyright-langserver", "--stdio"], "python"),
        ("pylsp", ["pylsp"], "python"),
    ],
    ".c": [("clangd", ["clangd", "--background-index=false"], "c")],
    ".h": [("clangd", ["clangd", "--background-index=false"], "c")],
    ".cc": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".cpp": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".cxx": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".hpp": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".hh": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".hxx": [("clangd", ["clangd", "--background-index=false"], "cpp")],
    ".rs": [("rust-analyzer", ["rust-analyzer"], "rust")],
    ".go": [("gopls", ["gopls"], "go")],
    ".js": [("typescript-language-server", ["typescript-language-server", "--stdio"], "javascript")],
    ".jsx": [("typescript-language-server", ["typescript-language-server", "--stdio"], "javascriptreact")],
    ".mjs": [("typescript-language-server", ["typescript-language-server", "--stdio"], "javascript")],
    ".cjs": [("typescript-language-server", ["typescript-language-server", "--stdio"], "javascript")],
    ".ts": [("typescript-language-server", ["typescript-language-server", "--stdio"], "typescript")],
    ".tsx": [("typescript-language-server", ["typescript-language-server", "--stdio"], "typescriptreact")],
    ".java": [("jdtls", ["jdtls"], "java")],
    ".cs": [("csharp-ls", ["csharp-ls"], "csharp")],
    ".php": [("phpactor", ["phpactor", "language-server"], "php")],
    ".sh": [("bash-language-server", ["bash-language-server", "start"], "shellscript")],
    ".bash": [("bash-language-server", ["bash-language-server", "start"], "shellscript")],
    ".yaml": [("yaml-language-server", ["yaml-language-server", "--stdio"], "yaml")],
    ".yml": [("yaml-language-server", ["yaml-language-server", "--stdio"], "yaml")],
    ".json": [("vscode-json-language-server", ["vscode-json-language-server", "--stdio"], "json")],
    ".sql": [("sqls", ["sqls"], "sql")],
    ".swift": [("sourcekit-lsp", ["sourcekit-lsp"], "swift")],
    ".zig": [("zls", ["zls"], "zig")],
}

_OPERATION_METHODS = {
    "hover": "textDocument/hover",
    "definition": "textDocument/definition",
    "references": "textDocument/references",
    "implementation": "textDocument/implementation",
    "document_symbols": "textDocument/documentSymbol",
    "workspace_symbols": "workspace/symbol",
    "prepare_call_hierarchy": "textDocument/prepareCallHierarchy",
    "incoming_calls": "callHierarchy/incomingCalls",
    "outgoing_calls": "callHierarchy/outgoingCalls",
}


class LspError(RuntimeError):
    """A safe, user-presentable LSP failure."""


def _project_root() -> Path:
    return Path(settings.BASE_DIR).resolve()


def _timeout() -> float:
    try:
        return max(2.0, min(float(os.environ.get("SIFO_LSP_TIMEOUT", "12")), 25.0))
    except (TypeError, ValueError):
        return DEFAULT_REQUEST_TIMEOUT


def _safe_env() -> dict[str, str]:
    # Do not forward API keys, database credentials, or the complete service env
    # into third-party language-server processes.
    allowed = (
        "PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR",
        "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "VIRTUAL_ENV",
        "SYSTEMROOT", "WINDIR",
    )
    return {key: os.environ[key] for key in allowed if os.environ.get(key)}


def _executable(command: list[str]) -> str | None:
    if not command or not isinstance(command[0], str):
        return None
    first = command[0]
    if os.path.isabs(first):
        return first if os.path.isfile(first) and os.access(first, os.X_OK) else None
    return shutil.which(first, path=os.environ.get("PATH"))


def _custom_servers() -> list[dict]:
    raw = os.environ.get("SIFO_LSP_SERVERS", "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    output = []
    for server_id, item in data.items():
        if not isinstance(server_id, str) or not isinstance(item, dict):
            continue
        command = item.get("command")
        extensions = item.get("extensions")
        language_id = item.get("language_id")
        if (
            not isinstance(command, list) or not command
            or len(command) > 16
            or not all(isinstance(part, str) and part and len(part) <= 300 for part in command)
            or not isinstance(extensions, list) or not extensions
            or len(extensions) > 40
            or not all(isinstance(ext, str) and ext.startswith(".") and len(ext) <= 16 for ext in extensions)
            or not isinstance(language_id, str) or not language_id or len(language_id) > 40
        ):
            continue
        executable = _executable(command)
        if not executable:
            continue
        output.append({
            "id": server_id[:80],
            "command": [executable, *command[1:]],
            "extensions": [ext.lower() for ext in extensions],
            "language_id": language_id,
            "source": "SIFO_LSP_SERVERS",
        })
    return output


def _available_servers() -> list[dict]:
    output = []
    seen = set()
    for item in _custom_servers():
        key = (item["id"], tuple(item["extensions"]))
        if key not in seen:
            output.append(item)
            seen.add(key)
    custom_extensions = {ext for item in output for ext in item["extensions"]}
    for extension, candidates in _CANDIDATES.items():
        if extension in custom_extensions:
            continue
        for server_id, command, language_id in candidates:
            executable = _executable(command)
            if executable:
                output.append({
                    "id": server_id,
                    "command": [executable, *command[1:]],
                    "extensions": [extension],
                    "language_id": language_id,
                    "source": "detected executable",
                })
                break
    return output


def tool_lsp_status() -> str:
    """List only language servers that are configured and currently executable."""
    root = _project_root()
    servers = _available_servers()
    available_by_extension = {}
    public_servers = []
    for server in servers:
        public_servers.append({
            "id": server["id"],
            "executable": server["command"][0],
            "extensions": server["extensions"],
            "language_id": server["language_id"],
            "source": server["source"],
            "configured_argument_count": max(0, len(server["command"]) - 1),
        })
        for extension in server["extensions"]:
            available_by_extension.setdefault(extension, []).append({
                "id": server["id"],
                "executable": server["command"][0],
                "language_id": server["language_id"],
                "source": server["source"],
            })
    payload = {
        "workspace": str(root),
        "transport": "Language Server Protocol over stdio",
        "servers_available": public_servers,
        "extensions_available": sorted(available_by_extension),
        "note": (
            "Only installed/configured executables are listed. SIFO never auto-installs "
            "language servers or downloads language toolchains."
        ),
    }
    return json.dumps(payload, ensure_ascii=False)


def _safe_project_file(file_path: str) -> tuple[Path, str]:
    if not isinstance(file_path, str) or not file_path.strip():
        raise LspError("file_path wajib diisi dengan path relatif dari root SIFO.")
    raw = file_path.strip().replace("\\", "/")
    if raw.startswith("/") or raw.startswith("file://"):
        raise LspError("Gunakan path relatif dari root repository SIFO.")
    parts = Path(raw).parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise LspError("Path file tidak valid.")
    if any(part in _BLOCKED_PARTS for part in parts):
        raise LspError("LSP tidak diizinkan membaca folder data, dependency, atau build.")
    if parts[-1] in _BLOCKED_FILES or (
        parts[-1].startswith(".env.") and parts[-1] != ".env.example"
    ):
        raise LspError("LSP tidak diizinkan membaca file rahasia atau database.")
    root = _project_root()
    candidate = root.joinpath(*parts)
    try:
        current = root
        for part in parts:
            current = current / part
            if current.is_symlink():
                raise LspError("Path dengan symbolic link tidak diizinkan untuk LSP.")
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
        if not resolved.is_file():
            raise LspError("Path harus menunjuk ke file source biasa.")
        if resolved.stat().st_size > MAX_DOCUMENT_BYTES:
            raise LspError("File terlalu besar untuk dianalisis LSP.")
        content = resolved.read_text(encoding="utf-8")
    except LspError:
        raise
    except (OSError, UnicodeError, ValueError):
        raise LspError("File tidak ditemukan atau bukan UTF-8 yang valid.") from None
    return resolved, content


def _server_for_extension(extension: str) -> dict:
    for server in _available_servers():
        if extension.lower() in server["extensions"]:
            return server
    candidates = _CANDIDATES.get(extension.lower(), [])
    if candidates:
        names = ", ".join(item[0] for item in candidates)
        raise LspError(
            f"Tidak ada language server untuk {extension} yang tersedia. Kandidat: {names}. "
            "Pasang secara terpisah atau konfigurasi SIFO_LSP_SERVERS."
        )
    raise LspError(f"Ekstensi {extension or '(tanpa ekstensi)'} belum didukung oleh katalog LSP SIFO.")


class _LspClient:
    def __init__(
        self,
        command: list[str],
        root: Path,
        request_timeout: float,
        server_extensions: list[str],
    ):
        self.command = command
        self.server_extensions = {extension.lower() for extension in server_extensions}
        self.root = root
        self.request_timeout = request_timeout
        self.process = None
        self.messages: queue.Queue = queue.Queue()
        self.pending_notifications: list[dict] = []
        self.write_lock = threading.Lock()
        self.next_id = 1
        self.reader = None
        self.server_capabilities = {}

    def start(self) -> None:
        try:
            self.process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=str(self.root),
                env=_safe_env(),
                bufsize=0,
                shell=False,
                start_new_session=(os.name == "posix"),
            )
        except (OSError, ValueError) as exc:
            raise LspError(f"Gagal memulai language server {self.command[0]}: {exc.__class__.__name__}") from None
        self.reader = threading.Thread(target=self._read_loop, name="sifo-lsp-reader", daemon=True)
        self.reader.start()
        root_uri = self.root.as_uri()
        initialize = self.request("initialize", {
            "processId": os.getpid(),
            "clientInfo": {"name": "SIFO Super Chat", "version": "native-lsp-bridge"},
            "rootUri": root_uri,
            "workspaceFolders": [{"uri": root_uri, "name": self.root.name or "SIFO"}],
            "capabilities": {
                "workspace": {
                    "configuration": True,
                    "workspaceFolders": True,
                    "symbol": {"dynamicRegistration": False},
                },
                "textDocument": {
                    "hover": {"dynamicRegistration": False, "contentFormat": ["markdown", "plaintext"]},
                    "definition": {"dynamicRegistration": False, "linkSupport": True},
                    "references": {"dynamicRegistration": False},
                    "implementation": {"dynamicRegistration": False, "linkSupport": True},
                    "documentSymbol": {
                        "dynamicRegistration": False,
                        "hierarchicalDocumentSymbolSupport": True,
                    },
                    "diagnostic": {
                        "dynamicRegistration": False,
                        "relatedDocumentSupport": False,
                    },
                    "callHierarchy": {"dynamicRegistration": False},
                },
                "general": {
                    "positionEncodings": ["utf-16"],
                },
            },
            "trace": "off",
        }, timeout=self.request_timeout)
        if not isinstance(initialize, dict):
            raise LspError("Language server tidak mengembalikan hasil initialize yang valid.")
        self.server_capabilities = initialize.get("capabilities") or {}
        self.notify("initialized", {})

    def _read_loop(self) -> None:
        try:
            stream = self.process.stdout
            if stream is None:
                return
            while True:
                headers = {}
                total_header_bytes = 0
                while True:
                    line = stream.readline()
                    if not line:
                        self.messages.put(None)
                        return
                    total_header_bytes += len(line)
                    if total_header_bytes > 16_384:
                        raise LspError("Header LSP terlalu besar.")
                    if line in (b"\r\n", b"\n"):
                        break
                    if b":" in line:
                        key, value = line.decode("ascii", errors="ignore").split(":", 1)
                        headers[key.strip().lower()] = value.strip()
                try:
                    length = int(headers.get("content-length", ""))
                except ValueError:
                    raise LspError("Header Content-Length LSP tidak valid.")
                if length < 0 or length > MAX_MESSAGE_BYTES:
                    raise LspError("Pesan LSP melebihi batas ukuran.")
                body_parts = []
                remaining = length
                while remaining:
                    chunk = stream.read(remaining)
                    if not chunk:
                        self.messages.put(None)
                        return
                    body_parts.append(chunk)
                    remaining -= len(chunk)
                body = b"".join(body_parts)
                message = json.loads(body.decode("utf-8"))
                if isinstance(message, dict):
                    self.messages.put(message)
        except Exception as exc:
            self.messages.put({"__reader_error__": exc.__class__.__name__})
            self.messages.put(None)

    def _send(self, message: dict) -> None:
        if not self.process or self.process.poll() is not None or self.process.stdin is None:
            raise LspError("Language server sudah berhenti.")
        body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(body) > MAX_MESSAGE_BYTES:
            raise LspError("Pesan keluar LSP melebihi batas ukuran.")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        try:
            payload = memoryview(header + body)
            with self.write_lock:
                while payload:
                    written = self.process.stdin.write(payload)
                    if not written:
                        raise BrokenPipeError("short write")
                    payload = payload[written:]
                self.process.stdin.flush()
        except (BrokenPipeError, OSError):
            raise LspError("Koneksi ke language server terputus.") from None

    def notify(self, method: str, params: dict) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def _respond_to_server_request(self, message: dict) -> None:
        method = message.get("method")
        params = message.get("params") or {}
        if method == "workspace/configuration":
            items = params.get("items", []) if isinstance(params, dict) else []
            result = [None] * len(items) if isinstance(items, list) else []
            self._send({"jsonrpc": "2.0", "id": message.get("id"), "result": result})
        elif method == "workspace/workspaceFolders":
            uri = self.root.as_uri()
            self._send({
                "jsonrpc": "2.0", "id": message.get("id"),
                "result": [{"uri": uri, "name": self.root.name or "SIFO"}],
            })
        elif method in {
            "client/registerCapability", "client/unregisterCapability",
            "window/workDoneProgress/create",
        }:
            self._send({"jsonrpc": "2.0", "id": message.get("id"), "result": None})
        else:
            self._send({
                "jsonrpc": "2.0", "id": message.get("id"),
                "error": {"code": -32601, "message": "Client request not supported by SIFO."},
            })

    def _next_message(self, deadline: float) -> dict:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LspError("Language server melewati batas waktu respons.")
        try:
            message = self.messages.get(timeout=remaining)
        except queue.Empty:
            raise LspError("Language server melewati batas waktu respons.") from None
        if message is None:
            raise LspError("Language server berhenti sebelum mengembalikan hasil.")
        if "__reader_error__" in message:
            raise LspError(f"Pesan LSP tidak dapat dibaca: {message['__reader_error__']}")
        if "method" in message and "id" in message:
            self._respond_to_server_request(message)
            return self._next_message(deadline)
        return message

    def request(self, method: str, params: dict, timeout: float | None = None):
        request_id = self.next_id
        self.next_id += 1
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        deadline = time.monotonic() + (timeout if timeout is not None else self.request_timeout)
        while True:
            message = self._next_message(deadline)
            if message.get("id") == request_id:
                if message.get("error"):
                    error = message["error"]
                    raise LspError(f"LSP {method}: {str(error.get('message') or 'request failed')[:500]}")
                return message.get("result")
            if "method" in message:
                self.pending_notifications.append(message)

    def wait_notification(self, method: str, uri: str, timeout: float):
        for index, item in enumerate(self.pending_notifications):
            params = item.get("params") or {}
            if item.get("method") == method and (not uri or params.get("uri") == uri):
                return self.pending_notifications.pop(index)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                message = self._next_message(deadline)
            except LspError:
                return None
            if message.get("method") == method:
                params = message.get("params") or {}
                if not uri or params.get("uri") == uri:
                    return message
            elif "method" in message:
                self.pending_notifications.append(message)
        return None

    def open_document(self, path: Path, text: str, language_id: str) -> str:
        uri = path.as_uri()
        self.notify("textDocument/didOpen", {
            "textDocument": {
                "uri": uri,
                "languageId": language_id,
                "version": 1,
                "text": text,
            }
        })
        return uri

    def close(self) -> None:
        process = self.process
        if process is None:
            return
        try:
            if process.poll() is None:
                try:
                    self.request("shutdown", {}, timeout=1.5)
                except Exception:
                    pass
                try:
                    self.notify("exit", {})
                except Exception:
                    pass
                try:
                    process.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    try:
                        if os.name == "posix":
                            os.killpg(process.pid, signal.SIGTERM)
                        else:
                            process.terminate()
                        process.wait(timeout=1.0)
                    except (OSError, subprocess.TimeoutExpired):
                        try:
                            if os.name == "posix":
                                os.killpg(process.pid, signal.SIGKILL)
                            else:
                                process.kill()
                        except OSError:
                            pass
                        process.wait(timeout=1.0)
        finally:
            for stream in (process.stdin, process.stdout):
                try:
                    if stream:
                        stream.close()
                except OSError:
                    pass
            self.process = None


def _open_client(file_path: str) -> tuple[_LspClient, Path, str, str]:
    path, text = _safe_project_file(file_path)
    server = _server_for_extension(path.suffix)
    compatible_extensions = sorted({
        extension
        for candidate in _available_servers()
        if candidate["id"] == server["id"]
        for extension in candidate["extensions"]
    })
    client = _LspClient(
        server["command"], _project_root(), _timeout(), compatible_extensions
    )
    try:
        client.start()
        uri = client.open_document(path, text, server["language_id"])
        return client, path, text, uri
    except Exception:
        client.close()
        raise


def _bound_result(value, depth: int = 0):
    if depth >= 8:
        return "[nested LSP result truncated]"
    if isinstance(value, str):
        return value[:6000] + (" [truncated]" if len(value) > 6000 else "")
    if isinstance(value, list):
        limited = [_bound_result(item, depth + 1) for item in value[:MAX_SYMBOL_RESULTS]]
        if len(value) > MAX_SYMBOL_RESULTS:
            limited.append({"truncated_items": len(value) - MAX_SYMBOL_RESULTS})
        return limited
    if isinstance(value, dict):
        return {
            str(key)[:120]: _bound_result(item, depth + 1)
            for key, item in list(value.items())[:100]
        }
    return value


def _compact(value, limit: int = MAX_RESULT_CHARS):
    text = json.dumps(_bound_result(value), ensure_ascii=False, indent=2, default=str)
    if len(text) > limit:
        return text[:limit] + "\n[Hasil dipotong oleh batas output SIFO.]"
    return text


def tool_lsp_diagnostics(file_path: str) -> str:
    client = None
    try:
        client, path, _text, uri = _open_client(file_path)
        notification = client.wait_notification(
            "textDocument/publishDiagnostics", uri, DIAGNOSTIC_WAIT_SECONDS
        )
        if notification is not None:
            params = notification.get("params") or {}
            diagnostics = params.get("diagnostics") or []
            return _compact({
                "file": str(path.relative_to(_project_root())),
                "server": client.command[0],
                "source": "textDocument/publishDiagnostics",
                "diagnostics": diagnostics[:100],
                "count": len(diagnostics),
            })
        try:
            result = client.request(
                "textDocument/diagnostic",
                {"textDocument": {"uri": uri}},
                timeout=2.0,
            )
            if isinstance(result, dict):
                items = result.get("items") or []
                return _compact({
                    "file": str(path.relative_to(_project_root())),
                    "server": client.command[0],
                    "source": "textDocument/diagnostic",
                    "diagnostics": items[:100],
                    "count": len(items),
                })
        except LspError:
            pass
        return _compact({
            "file": str(path.relative_to(_project_root())),
            "server": client.command[0],
            "diagnostics": None,
            "status": (
                "Server tidak mengirim push diagnostics dan tidak mengembalikan pull diagnostics. "
                "Ini bukan bukti bahwa file bebas error."
            ),
        })
    except LspError as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    finally:
        if client:
            client.close()


def tool_lsp_query(
    operation: str,
    file_path: str = "",
    line: int = 0,
    character: int = 0,
    query: str = "",
    call_item: dict | None = None,
) -> str:
    if operation not in _OPERATION_METHODS:
        return json.dumps({"error": "Operasi LSP tidak didukung."}, ensure_ascii=False)
    if not isinstance(line, int) or not isinstance(character, int) or line < 0 or character < 0:
        return json.dumps({"error": "line dan character harus bilangan bulat nol-based."}, ensure_ascii=False)
    if not isinstance(query, str) or len(query) > 500:
        return json.dumps({"error": "Query symbol maksimal 500 karakter."}, ensure_ascii=False)
    if operation in {"incoming_calls", "outgoing_calls"} and not isinstance(call_item, dict):
        return json.dumps({"error": "call_item harus diambil dari hasil prepare_call_hierarchy."}, ensure_ascii=False)
    client = None
    try:
        path = None
        uri = None
        if operation == "workspace_symbols" and not file_path:
            raise LspError("Untuk workspace_symbols, isi file_path sebagai penentu language server.")
        client, path, _text, uri = _open_client(file_path)
        if operation == "workspace_symbols":
            params = {"query": query}
        elif operation in {"incoming_calls", "outgoing_calls"}:
            if not isinstance(call_item, dict) or not isinstance(call_item.get("uri"), str):
                raise LspError("Call hierarchy item tidak valid; gunakan item dari hasil prepare_call_hierarchy.")
            parsed = urlparse(call_item["uri"])
            if parsed.scheme != "file" or parsed.netloc not in {"", "localhost"}:
                raise LspError("Call hierarchy item harus menunjuk ke file lokal dalam workspace SIFO.")
            call_path = Path(unquote(parsed.path))
            try:
                relative = call_path.resolve(strict=True).relative_to(_project_root()).as_posix()
                safe_call_path, _safe_text = _safe_project_file(relative)
            except (OSError, ValueError, LspError):
                raise LspError("Call hierarchy item berada di luar source workspace yang diizinkan.") from None
            if safe_call_path.suffix.lower() not in client.server_extensions:
                raise LspError("Call hierarchy item berasal dari bahasa/server lain.")
            if len(json.dumps(call_item, ensure_ascii=False)) > 64 * 1024:
                raise LspError("Call hierarchy item terlalu besar.")
            params = {"item": call_item}
        else:
            params = {
                "textDocument": {"uri": uri},
                "position": {"line": line, "character": character},
            }
            if operation == "references":
                params["context"] = {"includeDeclaration": True}
        result = client.request(_OPERATION_METHODS[operation], params)
        return _compact({
            "operation": operation,
            "file": str(path.relative_to(_project_root())) if path else "",
            "server": client.command[0],
            "result": result,
        })
    except LspError as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    finally:
        if client:
            client.close()


def lsp_tool_dispatch(name: str, arguments: dict | None = None) -> str:
    arguments = arguments if isinstance(arguments, dict) else {}
    try:
        if name == "lsp_status":
            return tool_lsp_status()
        if name == "lsp_diagnostics":
            return tool_lsp_diagnostics(arguments.get("file_path", ""))
        if name == "lsp_query":
            return tool_lsp_query(
                operation=arguments.get("operation", ""),
                file_path=arguments.get("file_path", ""),
                line=arguments.get("line", 0),
                character=arguments.get("character", 0),
                query=arguments.get("query", ""),
                call_item=arguments.get("call_item"),
            )
    except Exception as exc:
        return json.dumps({"error": f"LSP tool gagal: {exc.__class__.__name__}"}, ensure_ascii=False)
    return json.dumps({"error": f"Unknown LSP tool: {name}"}, ensure_ascii=False)


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "lsp_status",
            "description": "Detect configured and installed Language Server Protocol servers for source files in the SIFO workspace. Does not install or start servers.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lsp_diagnostics",
            "description": "Open one source file with its real language server and return push/pull diagnostics. No diagnostics notification is not proof that the file has no errors. file_path must be relative to SIFO repository root.",
            "parameters": {
                "type": "object",
                "properties": {"file_path": {"type": "string"}},
                "required": ["file_path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lsp_query",
            "description": "Use the real LSP server for hover, definition, references, implementation, document symbols, workspace symbols, and call hierarchy. line and character are zero-based LSP UTF-16 positions. Workspace paths must be relative to SIFO root.",
            "parameters": {
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "enum": list(_OPERATION_METHODS),
                    },
                    "file_path": {"type": "string"},
                    "line": {"type": "integer", "minimum": 0},
                    "character": {"type": "integer", "minimum": 0},
                    "query": {"type": "string", "maxLength": 500},
                    "call_item": {"type": "object"},
                },
                "required": ["operation", "file_path"],
                "additionalProperties": False,
            },
        },
    },
]
