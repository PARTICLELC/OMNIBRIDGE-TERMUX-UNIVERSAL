#!/usr/bin/env python3
"""Loopback-only OMNIBRIDGE local API. Standard library only."""
import hashlib
import hmac
import json
import os
import platform
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
MAX_BODY = 2_000_000
MAX_FILE = 1_000_000

def config():
    if not CONFIG_PATH.is_file():
        raise RuntimeError("config.json missing; run setup_termux.sh first")
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    root = Path(data["workspace_root"]).expanduser().resolve()
    if not root.is_dir():
        raise RuntimeError("workspace_root must already exist")
    return data, root

def digest(data):
    return hashlib.sha256(data).hexdigest()

def target_path(root, relative):
    if not isinstance(relative, str) or not relative or relative.startswith("/"):
        raise ValueError("A non-empty relative path is required")
    target = (root / unquote(relative)).resolve()
    if target != root and root not in target.parents:
        raise ValueError("Path is outside the configured workspace")
    return target

class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, value):
        raw = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def authorize(self, cfg):
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + str(cfg.get("bridge_token", ""))
        return bool(cfg.get("bridge_token")) and hmac.compare_digest(supplied, expected)

    def body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > MAX_BODY:
            raise ValueError("Invalid request size")
        value = json.loads(self.rfile.read(length))
        if not isinstance(value, dict):
            raise ValueError("JSON object required")
        return value

    def do_GET(self):
        try:
            cfg, root = config()
            if not self.authorize(cfg):
                return self.send_json(401, {"error": "authentication required"})
            path = urlsplit(self.path).path
            if path == "/status":
                return self.send_json(200, {
                    "bridge": "OMNIBRIDGE_TERMUX",
                    "status": "ONLINE",
                    "time": time.time(),
                    "platform": platform.platform(),
                    "python": platform.python_version(),
                    "workspace_configured": root.is_dir(),
                })
            if path.startswith("/files/"):
                target = target_path(root, path[len("/files/"):])
                if not target.is_file() or target.is_symlink():
                    raise ValueError("Regular file not found")
                raw = target.read_bytes()
                if len(raw) > MAX_FILE:
                    raise ValueError("File exceeds size limit")
                return self.send_json(200, {
                    "path": str(target.relative_to(root)),
                    "size": len(raw),
                    "sha256": digest(raw),
                    "content": raw.decode("utf-8", errors="replace"),
                })
            return self.send_json(404, {"error": "unknown endpoint"})
        except Exception as exc:
            return self.send_json(400, {"error": str(exc)})

    def do_POST(self):
        try:
            cfg, root = config()
            if not self.authorize(cfg):
                return self.send_json(401, {"error": "authentication required"})
            payload = self.body()
            path = urlsplit(self.path).path
            if path == "/write":
                target = target_path(root, payload.get("path"))
                content = payload.get("content")
                expected = payload.get("expected_sha256")
                if not isinstance(content, str):
                    raise ValueError("content must be text")
                raw = content.encode()
                if len(raw) > MAX_FILE:
                    raise ValueError("file exceeds size limit")
                if not target.parent.is_dir():
                    raise ValueError("parent directory must exist")
                if target.exists():
                    if not target.is_file() or target.is_symlink():
                        raise ValueError("target must be a regular file")
                    old = target.read_bytes()
                    current = digest(old)
                else:
                    old, current = None, "MISSING"
                if expected != current:
                    raise ValueError("file changed since inspection; read it again")
                backup = None
                if old is not None:
                    backup_dir = root / ".omnibridge-backups"
                    backup_dir.mkdir(exist_ok=True)
                    backup = backup_dir / (target.name + "." + str(int(time.time())) + ".bak")
                    backup.write_bytes(old)
                temp = target.with_name(target.name + ".omnibridge-tmp")
                try:
                    temp.write_bytes(raw)
                    os.replace(temp, target)
                finally:
                    if temp.exists():
                        temp.unlink()
                return self.send_json(200, {
                    "status": "WRITE_COMPLETE",
                    "path": str(target.relative_to(root)),
                    "sha256": digest(raw),
                    "backup": str(backup.relative_to(root)) if backup else None,
                })
            if path == "/exec":
                if cfg.get("allow_exec") is not True:
                    raise ValueError("process execution is disabled in config")
                argv = payload.get("argv")
                allowed = cfg.get("allowed_executables", [])
                if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
                    raise ValueError("argv must be a non-empty string array")
                if argv[0] not in allowed:
                    raise ValueError("executable is not allowlisted")
                result = subprocess.run(
                    argv, cwd=str(root), capture_output=True, text=True,
                    timeout=60, shell=False,
                )
                return self.send_json(200, {
                    "argv": argv, "return_code": result.returncode,
                    "stdout": result.stdout[-12000:], "stderr": result.stderr[-12000:],
                })
            return self.send_json(404, {"error": "unknown endpoint"})
        except subprocess.TimeoutExpired:
            return self.send_json(408, {"error": "process timed out"})
        except Exception as exc:
            return self.send_json(400, {"error": str(exc)})

    def log_message(self, fmt, *args):
        return

def main():
    cfg, _ = config()
    host = cfg.get("local_host", "127.0.0.1")
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise SystemExit("For safety, local_host must be loopback only")
    port = int(cfg.get("local_port", 8765))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"OMNIBRIDGE local API listening on {host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
