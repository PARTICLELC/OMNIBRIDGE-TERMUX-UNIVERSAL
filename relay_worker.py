#!/usr/bin/env python3
"""Supabase relay worker. Standard library only; no shell-string execution."""
import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"

def load_config():
    if not CONFIG_PATH.is_file():
        raise RuntimeError("config.json missing; run setup_termux.sh")
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    required = ("supabase_url", "supabase_publishable_key", "relay_token", "bridge_token", "device_id")
    missing = [key for key in required if not cfg.get(key) or "YOUR_" in str(cfg.get(key)) or "PASTE_" in str(cfg.get(key))]
    if missing:
        raise RuntimeError("Complete config.json fields: " + ", ".join(missing))
    return cfg

def request_json(url, method="GET", payload=None, bearer=None, apikey=None):
    body = None if payload is None else json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    if apikey:
        headers["apikey"] = apikey
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read(2_100_000)
            return json.loads(raw.decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read(1200).decode(errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from None

def relay(cfg, payload):
    url = cfg["supabase_url"].rstrip("/") + "/functions/v1/omnibridge-relay"
    return request_json(url, "POST", payload, cfg["relay_token"], cfg["supabase_publishable_key"])

def local(cfg, path, method="GET", payload=None):
    url = f"http://{cfg.get('local_host','127.0.0.1')}:{int(cfg.get('local_port',8765))}{path}"
    return request_json(url, method, payload, cfg["bridge_token"])

def dispatch(cfg, job):
    action = job.get("action")
    payload = job.get("payload") or {}
    if action == "status":
        return local(cfg, "/status")
    if action == "read_file":
        relative = payload.get("path")
        if not isinstance(relative, str) or not relative or relative.startswith("/"):
            raise RuntimeError("read_file requires a relative path")
        return local(cfg, "/files/" + urllib.parse.quote(relative, safe="/"))
    if action == "write_file":
        return local(cfg, "/write", "POST", {
            "path": payload.get("path"),
            "content": payload.get("content"),
            "expected_sha256": payload.get("expected_sha256"),
        })
    if action == "exec":
        argv = payload.get("argv")
        if not isinstance(argv, list) or not argv:
            raise RuntimeError("exec requires an argv array")
        return local(cfg, "/exec", "POST", {"argv": argv})
    raise RuntimeError("unsupported job action")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=None)
    args = parser.parse_args()
    cfg = load_config()
    interval = args.interval if args.interval is not None else float(cfg.get("poll_interval_seconds", 4))
    if interval < 1:
        raise RuntimeError("poll interval must be at least one second")

    registered = relay(cfg, {
        "op": "device_register",
        "device_id": cfg["device_id"],
        "device_name": cfg.get("device_name", "Termux device"),
        "platform": "Android / Termux",
        "client_version": "2.0.0",
    })
    if not registered.get("ok"):
        raise RuntimeError("device registration failed")
    print("OMNIBRIDGE device registered; relay polling started", flush=True)

    while True:
        try:
            response = relay(cfg, {"op": "poll", "device_id": cfg["device_id"]})
            job = response.get("job")
            if not job:
                if args.once:
                    print("No pending job")
                    return
                time.sleep(interval)
                continue
            job_id = job.get("id")
            try:
                result = dispatch(cfg, job)
                completion = {"op": "complete", "id": job_id, "device_id": cfg["device_id"],
                              "result": {"ok": True, "response": result}, "failed": False}
            except Exception as exc:
                completion = {"op": "complete", "id": job_id, "device_id": cfg["device_id"],
                              "result": {"ok": False, "error": str(exc)[:1200]}, "failed": True}
            relay(cfg, completion)
            print(f"JOB_FINISHED {job_id}", flush=True)
            if args.once:
                return
        except KeyboardInterrupt:
            print("Worker stopped by operator", flush=True)
            return
        except Exception as exc:
            print("RELAY_ERROR " + str(exc)[:400], flush=True)
            if args.once:
                raise
            time.sleep(max(interval, 5))

if __name__ == "__main__":
    main()
