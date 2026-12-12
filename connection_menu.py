#!/usr/bin/env python3
"""Minimal Termux setup and operations menu."""
import json
import os
import secrets
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONFIG = BASE / "config.json"

def load():
    if not CONFIG.is_file():
        raise RuntimeError("config.json missing; run bash setup_termux.sh")
    return json.loads(CONFIG.read_text(encoding="utf-8"))

def save(cfg):
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    CONFIG.chmod(0o600)

def setup():
    cfg = load()
    for key, prompt in (
        ("supabase_url", "Supabase project URL"),
        ("supabase_publishable_key", "Supabase publishable key"),
        ("relay_token", "OMNIBRIDGE relay token"),
        ("device_name", "Device display name"),
        ("workspace_root", "Workspace directory"),
    ):
        value = input(f"{prompt} [{cfg.get(key,'')}]: ").strip()
        if value:
            cfg[key] = value
    root = Path(cfg["workspace_root"]).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    cfg["workspace_root"] = str(root)
    if not cfg.get("bridge_token") or cfg["bridge_token"] == "GENERATE_LOCALLY_DURING_SETUP":
        cfg["bridge_token"] = secrets.token_urlsafe(48)
    if not cfg.get("device_id") or cfg["device_id"] == "GENERATE_LOCALLY_DURING_SETUP":
        cfg["device_id"] = str(uuid.uuid4())
    save(cfg)
    print("Local configuration saved with mode 600.")

def diagnostics():
    cfg = load()
    print("Device ID:", cfg.get("device_id"))
    print("Workspace:", Path(cfg["workspace_root"]).expanduser())
    for key in ("supabase_url", "supabase_publishable_key", "relay_token", "bridge_token"):
        print(key + ":", "SET" if cfg.get(key) and not any(mark in str(cfg[key]) for mark in ("REPLACE", "YOUR_", "PASTE_")) else "MISSING")
    try:
        from relay_worker import local
        print("Local bridge:", local(cfg, "/status").get("status", "UNKNOWN"))
    except Exception as exc:
        print("Local bridge: unavailable (" + str(exc) + ")")

def view_handbook():
    path = BASE / "docs" / "SETUP_A_TO_Z.md"
    pager = shutil.which("less") or shutil.which("more")
    if pager:
        subprocess.run([pager, str(path)], check=False)
    else:
        print(path.read_text(encoding="utf-8"))

def view_activation():
    path = BASE / "docs" / "ACTIVATION.md"
    pager = shutil.which("less") or shutil.which("more")
    if pager:
        subprocess.run([pager, str(path)], check=False)
    else:
        print(path.read_text(encoding="utf-8"))

def start_bridge():
    logdir = BASE / "logs"
    logdir.mkdir(exist_ok=True)
    with (logdir / "bridge.log").open("a") as log:
        proc = subprocess.Popen([sys.executable, str(BASE / "bridge_server.py")],
                                cwd=BASE, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=log, start_new_session=True)
    print("Bridge process started; PID", proc.pid)

def start_worker():
    logdir = BASE / "logs"
    logdir.mkdir(exist_ok=True)
    with (logdir / "worker.log").open("a") as log:
        proc = subprocess.Popen([sys.executable, str(BASE / "relay_worker.py")],
                                cwd=BASE, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=log, start_new_session=True)
    print("Worker process started; PID", proc.pid)

def start_supervisor():
    subprocess.run(["bash", str(BASE / "start.sh")], cwd=BASE, check=True)

def view_logs():
    for name in ("supervisor.log", "bridge.log", "worker.log"):
        path = BASE / "logs" / name
        print("\n--- " + name + " ---")
        if path.is_file():
            print("\n".join(path.read_text(errors="replace").splitlines()[-25:]))
        else:
            print("(not created yet)")

def main():
    actions = {"1": setup, "2": diagnostics, "3": view_handbook,
               "4": start_bridge, "5": start_worker, "6": start_supervisor,
               "7": view_logs, "8": view_activation}
    while True:
        print("\nOMNIBRIDGE TERMUX — UNIVERSAL CONTROL")
        print("1  Configure this installation")
        print("2  Run diagnostics")
        print("3  Read complete A-to-Z handbook")
        print("4  Start local bridge")
        print("5  Start Supabase worker")
        print("6  Start 24-hour supervisor")
        print("7  View service logs")
        print("8  Read ChatGPT activation package")
        print("0  Exit")
        choice = input("Select: ").strip()
        if choice == "0":
            return
        action = actions.get(choice)
        if not action:
            print("Choose a listed option.")
            continue
        try:
            action()
        except Exception as exc:
            print("ERROR:", exc)
        input("Press Enter to continue...")

if __name__ == "__main__":
    main()
