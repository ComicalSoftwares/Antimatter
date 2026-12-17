import asyncio
from functools import lru_cache
import os
import shutil
import sys
from pathlib import Path

try:
    import orjson as _json

    def _dumps(obj):
        return _json.dumps(obj)

    def _loads(raw):
        return _json.loads(raw)

except ImportError:
    import json as _json

    def _dumps(obj):
        return _json.dumps(obj, separators=(",", ":")).encode("utf-8")

    def _loads(raw):
        return _json.loads(raw)


IS_WINDOWS = sys.platform == "win32"
IS_FROZEN = bool(getattr(sys, "frozen", False))

LANG_SERVERS = {
    "python": [sys.executable, "-m", "pylsp"],
}

# Antimatter shows issues through ruff, so pylsp's own linters would only add latency.
PYLSP_PLUGINS = {
    "pycodestyle": {"enabled": False},
    "pyflakes": {"enabled": False},
    "mccabe": {"enabled": False},
    "autopep8": {"enabled": False},
    "yapf": {"enabled": False},
    "pylint": {"enabled": False},
}


@lru_cache(maxsize=256)
def path_to_uri(path):
    return Path(path).resolve().as_uri()


@lru_cache(maxsize=64)
def _find_venv_python(root_path):
    if not root_path:
        return None
    root = Path(root_path).resolve()
    for folder in (root, *root.parents[:4]):
        for rel in ("bin/python", "Scripts/python.exe"):
            candidate = folder / ".venv" / rel
            if candidate.is_file():
                return str(candidate)
    return None


def _is_same_exe(a, b):
    if not a or not b:
        return False
    try:
        pa = os.path.normcase(os.path.realpath(a))
        pb = os.path.normcase(os.path.realpath(b))
        return pa == pb
    except OSError:
        return os.path.normcase(a) == os.path.normcase(b)


def _windows_python_lsp_cmd(root_path):
    if not IS_FROZEN:
        return [sys.executable, "-m", "pylsp"]

    app_exe = sys.executable
    if root_path:
        venv_py = _find_venv_python(root_path)
        if venv_py and not _is_same_exe(venv_py, app_exe):
            return [venv_py, "-m", "pylsp"]

    for candidate in ("py", "python", "python3"):
        found = shutil.which(candidate)
        if found and not _is_same_exe(found, app_exe):
            if candidate == "py":
                return [found, "-3", "-m", "pylsp"]
            return [found, "-m", "pylsp"]

    pylsp_exe = shutil.which("pylsp")
    if pylsp_exe and not _is_same_exe(pylsp_exe, app_exe):
        return [pylsp_exe]

    return None


def _resolve_server_cmd(language, root_path):
    if IS_WINDOWS and language == "python":
        return _windows_python_lsp_cmd(root_path)
    cmd = LANG_SERVERS.get(language)
    if IS_FROZEN and cmd and _is_same_exe(cmd[0], sys.executable):
        fallback = shutil.which("python3") or shutil.which("python")
        if fallback and not _is_same_exe(fallback, sys.executable):
            return [fallback, "-m", "pylsp"]
        return None
    return cmd


class LspClient:
    INIT_TIMEOUT = 20
    REQUEST_TIMEOUT = 5
    COMPLETE_TIMEOUT = 3
    MAX_COMPLETIONS = 200

    def __init__(self):
        self._proc = None
        self._id = 0
        self._pending = {}
        self._reader_task = None
        self._version = 0
        self._uri = None
        self._language = None
        self._loop = None
        self._ready = False
        self._start_lock = None
        self._write_lock = None

    @property
    def alive(self):
        return self._proc is not None and self._proc.returncode is None

    @property
    def running(self):
        return self._ready and self.alive

    async def start(self, language, root_path):
        if self._start_lock is None:
            self._start_lock = asyncio.Lock()
        async with self._start_lock:
            if self.running:
                return True
            await self.stop()
            return await self._start(language, root_path)

    async def _start(self, language, root_path):
        cmd = _resolve_server_cmd(language, root_path)
        if not cmd:
            print(f"[LSP] No language server configured for '{language}'.")
            return False

        self._loop = asyncio.get_running_loop()
        self._write_lock = asyncio.Lock()

        kwargs = {}
        if IS_WINDOWS:
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                **kwargs,
            )
        except Exception as e:
            print(f"[LSP] Failed to launch the language server: {e}")
            return False

        self._proc = proc
        self._language = language
        self._reader_task = self._loop.create_task(self._read_loop(proc))

        result = await self._request(
            "initialize",
            {
                "processId": os.getpid(),
                "rootUri": path_to_uri(root_path),
                "capabilities": {
                    "textDocument": {
                        "completion": {"completionItem": {"snippetSupport": False}},
                        "rename": {"prepareSupport": False},
                    },
                    "workspace": {
                        "configuration": True,
                        "workspaceEdit": {"documentChanges": True},
                    },
                },
            },
            timeout=self.INIT_TIMEOUT,
        )

        if result is None:
            print(
                "[LSP] The server didn't answer 'initialize'. "
                "Is python-lsp-server installed?"
            )
            await self.stop()
            return False

        await self._notify("initialized", {})

        settings = {"plugins": dict(PYLSP_PLUGINS)}
        venv_python = _find_venv_python(root_path)
        if venv_python:
            settings["plugins"]["jedi"] = {"environment": venv_python}
        await self._notify(
            "workspace/didChangeConfiguration", {"settings": {"pylsp": settings}}
        )

        self._ready = True
        return True

    async def stop(self):
        proc = self._proc
        was_ready = self._ready
        self._ready = False
        if proc is None:
            self._fail_pending()
            return

        if was_ready and proc.returncode is None:
            try:
                await self._request("shutdown", None, timeout=1.5)
                await self._notify("exit", None)
            except Exception:
                pass

        if self._reader_task:
            self._reader_task.cancel()
            self._reader_task = None

        try:
            if proc.stdin:
                proc.stdin.close()
        except Exception:
            pass

        if proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), timeout=0.8)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

        self._proc = None
        self._uri = None
        self._fail_pending()

    async def did_open(self, path, text):
        if not self.alive:
            return
        self._uri = path_to_uri(path)
        self._version = 1
        await self._notify(
            "textDocument/didOpen",
            {
                "textDocument": {
                    "uri": self._uri,
                    "languageId": self._language,
                    "version": self._version,
                    "text": text,
                },
            },
        )

    async def did_change(self, text):
        if not self.running or not self._uri:
            return
        self._version += 1
        await self._notify(
            "textDocument/didChange",
            {
                "textDocument": {"uri": self._uri, "version": self._version},
                "contentChanges": [{"text": text}],
            },
        )

    async def did_close(self):
        if not self.running or not self._uri:
            return
        uri = self._uri
        self._uri = None
        await self._notify("textDocument/didClose", {"textDocument": {"uri": uri}})

    async def complete(self, line, col):
        if not self.running or not self._uri:
            return []

        result = await self._request(
            "textDocument/completion",
            {
                "textDocument": {"uri": self._uri},
                "position": {"line": line, "character": col},
            },
            timeout=self.COMPLETE_TIMEOUT,
        )

        if not result:
            return []
        items = result if isinstance(result, list) else result.get("items", [])
        if not items:
            return []

        items = sorted(items, key=lambda i: i.get("sortText") or i.get("label", ""))

        completions = []
        for item in items[: self.MAX_COMPLETIONS]:
            label = item.get("label", "")
            if not label:
                continue
            completions.append(
                {
                    "label": label,
                    "insert": item.get("insertText") or label,
                    "kind": item.get("kind"),
                }
            )
        return completions

    async def rename(self, line, col, new_name):
        if not self.running or not self._uri or not new_name:
            return None

        result = await self._request(
            "textDocument/rename",
            {
                "textDocument": {"uri": self._uri},
                "position": {"line": line, "character": col},
                "newName": new_name,
            },
            timeout=self.REQUEST_TIMEOUT,
        )
        if not result:
            return None

        edits_by_uri = {}
        doc_changes = result.get("documentChanges")
        if doc_changes:
            for change in doc_changes:
                uri = change.get("textDocument", {}).get("uri")
                if uri:
                    edits_by_uri.setdefault(uri, []).extend(change.get("edits", ()))
        else:
            changes = result.get("changes")
            if changes:
                for uri, edits in changes.items():
                    edits_by_uri.setdefault(uri, []).extend(edits)

        return edits_by_uri or None

    async def references(self, line, col, include_declaration=True):
        if not self.running or not self._uri:
            return []

        result = await self._request(
            "textDocument/references",
            {
                "textDocument": {"uri": self._uri},
                "position": {"line": line, "character": col},
                "context": {"includeDeclaration": include_declaration},
            },
            timeout=self.REQUEST_TIMEOUT,
        )
        if not result or not isinstance(result, list):
            return []

        refs = []
        for loc in result:
            uri = loc.get("uri")
            rng = loc.get("range") or {}
            start = rng.get("start") or {}
            end = rng.get("end") or {}
            if uri and "line" in start and "character" in start:
                refs.append(
                    {
                        "uri": uri,
                        "line": start["line"],
                        "character": start["character"],
                        "end_line": end.get("line", start["line"]),
                        "end_character": end.get(
                            "character", start["character"] + 1
                        ),
                    }
                )
        return refs

    async def _request(self, method, params, timeout=None):
        if not self.alive:
            return None
        self._id += 1
        rid = self._id
        future = self._loop.create_future()
        self._pending[rid] = future
        try:
            await self._send(self._message(method, params, rid))
            return await asyncio.wait_for(future, timeout or self.REQUEST_TIMEOUT)
        except asyncio.TimeoutError:
            return None
        except Exception as e:
            print(f"[LSP] '{method}' failed: {e}")
            return None
        finally:
            self._pending.pop(rid, None)

    async def _notify(self, method, params):
        await self._send(self._message(method, params))

    @staticmethod
    def _message(method, params, rid=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if rid is not None:
            msg["id"] = rid
        if params is not None:
            msg["params"] = params
        return msg

    async def _send(self, msg):
        proc = self._proc
        if proc is None or proc.returncode is not None or proc.stdin is None:
            return
        if self._write_lock is None:
            self._write_lock = asyncio.Lock()
        body = _dumps(msg)
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        async with self._write_lock:
            try:
                proc.stdin.write(header + body)
                await proc.stdin.drain()
            except Exception as e:
                print(f"[LSP] Send error: {e}")

    async def _read_loop(self, proc):
        try:
            while True:
                length = 0
                while True:
                    raw = await proc.stdout.readline()
                    if not raw:
                        return
                    if raw in (b"\r\n", b"\n"):
                        break
                    line = raw.decode("ascii", "ignore").strip()
                    if not line:
                        break
                    name, sep, value = line.partition(":")
                    if sep and name.lower() == "content-length":
                        try:
                            length = int(value.strip())
                        except ValueError:
                            length = 0
                if length <= 0:
                    continue

                body = await proc.stdout.readexactly(length)
                try:
                    msg = _loads(body)
                except Exception:
                    continue
                await self._dispatch(msg)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception as e:
            print(f"[LSP] Read loop error: {e}")
        finally:
            if proc is self._proc:
                self._ready = False
            self._fail_pending()

    async def _dispatch(self, msg):
        method = msg.get("method")
        rid = msg.get("id")

        if method is not None:
            if rid is not None:
                result = None
                if method == "workspace/configuration":
                    items = (msg.get("params") or {}).get("items") or []
                    result = [None] * len(items)
                await self._send({"jsonrpc": "2.0", "id": rid, "result": result})
            return

        future = self._pending.get(rid)
        if future is None or future.done():
            return
        if "error" in msg:
            err_msg = (msg["error"] or {}).get("message", "LSP error")
            future.set_exception(Exception(err_msg))
        else:
            future.set_result(msg.get("result"))

    def _fail_pending(self):
        for future in self._pending.values():
            if not future.done():
                future.set_result(None)
        self._pending.clear()
