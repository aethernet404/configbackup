#!/usr/bin/env python3
"""
ConfigBackup — Automated config backups to GitHub.
Backs up your important config files and pushes them to a private GitHub repo.
One command, zero config if you want defaults.

Usage:
  python3 configbackup.py           # Backup with default paths
  python3 configbackup.py --init    # Configure paths and repo
  python3 configbackup.py --daemon  # Run on a schedule
"""

import argparse
import json
import os
import shutil
import subprocess
import tarfile
import time
from datetime import datetime
from pathlib import Path

VERSION = "1.0.0"
CONFIG_DIR = Path.home() / ".config" / "configbackup"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_PATHS = [
    "~/.ssh/config",
    "~/.config/healthbot/config.json",
    "~/.config/alertme/config.json",
    "~/.config/statuspage/config.json",
    "~/.config/dockwatch/config.json",
    "/etc/nginx/nginx.conf",
    "/etc/nginx/sites-enabled/",
    "/etc/docker/daemon.json",
    "/etc/fstab",
    "/etc/hosts",
    "/etc/resolv.conf"
]

DEFAULT_CONFIG = {
    "backup_dir": "~/.configbackup-store",
    "github_repo": "",
    "github_branch": "main",
    "paths": DEFAULT_PATHS,
    "schedule_hours": 24,
    "max_backups": 30,
    "compress": True
}


def get_config():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        return {**DEFAULT_CONFIG, **json.loads(CONFIG_FILE.read_text())}
    save_config(DEFAULT_CONFIG)
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


def expand_path(p):
    return Path(os.path.expanduser(os.path.expandvars(p)))


def backup(cfg, msg=""):
    backup_dir = expand_path(cfg["backup_dir"])
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = backup_dir / ts
    run_dir.mkdir(parents=True, exist_ok=True)

    count = 0
    for p in cfg.get("paths", []):
        src = expand_path(p)
        if not src.exists():
            print(f"  — {p} (not found)")
            continue
        dst = run_dir / src.relative_to(src.anchor) if src.is_absolute() else run_dir / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_file():
            shutil.copy2(src, dst)
            print(f"  ✓ {p}")
            count += 1
        elif src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
            print(f"  ✓ {p}/ ({len(list(src.rglob('*')))} files)")
            count += 1

    # Create archive
    if cfg.get("compress") and count > 0:
        archive = backup_dir / f"backup_{ts}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(run_dir, arcname=ts)
        shutil.rmtree(run_dir)
        print(f"\n  → Compressed: {archive} ({archive.stat().st_size // 1024}KB)")
    elif count == 0:
        shutil.rmtree(run_dir)
        print("\n  Nothing to backup.")

    # Prune old backups
    archives = sorted(backup_dir.glob("backup_*.tar.gz"), reverse=True)
    max_b = cfg.get("max_backups", 30)
    for old in archives[max_b:]:
        old.unlink()
        print(f"  Pruned: {old.name}")

    # Push to GitHub if configured
    repo = cfg.get("github_repo", "")
    if repo and count > 0:
        push_to_github(repo, cfg["github_branch"], backup_dir, ts)

    return count


def push_to_github(repo, branch, backup_dir, ts):
    tmp = Path("/tmp") / f"configbackup-{ts}"
    try:
        subprocess.run(["git", "clone", f"git@github.com:{repo}.git", str(tmp), "--branch", branch, "--single-branch", "--depth", "1"],
                       capture_output=True, timeout=30)
    except:
        subprocess.run(["git", "init", str(tmp)])
        subprocess.run(["git", "-C", str(tmp), "checkout", "-b", branch])
        subprocess.run(["git", "-C", str(tmp), "remote", "add", "origin", f"git@github.com:{repo}.git"],
                       capture_output=True)

    dst = tmp / "backups" / ts
    dst.mkdir(parents=True, exist_ok=True)
    for a in backup_dir.glob("backup_*.tar.gz"):
        shutil.copy2(a, dst)
    (tmp / "latest.txt").write_text(ts + "\n")

    subprocess.run(["git", "-C", str(tmp), "add", "-A"])
    subprocess.run(["git", "-C", str(tmp), "commit", "-m", f"Config backup {ts}"], capture_output=True)
    r = subprocess.run(["git", "-C", str(tmp), "push", "origin", branch], capture_output=True, timeout=60)
    if r.returncode == 0:
        print(f"  → Pushed to GitHub: {repo}")
    else:
        print(f"  ! Push failed (no GitHub key configured?)")
    shutil.rmtree(tmp)


def init_config():
    cfg = get_config()
    print("=== ConfigBackup Setup ===")
    print("Default paths include common config files.")
    print(f"Add custom paths to {CONFIG_FILE} later.")

    repo = input(f"GitHub repo (user/repo) for backups (optional): ").strip()
    if repo:
        cfg["github_repo"] = repo

    cfg["schedule_hours"] = int(input(f"Backup interval (hours) [{cfg['schedule_hours']}]: ") or cfg['schedule_hours'])
    save_config(cfg)
    print(f"\n[+] Config saved to {CONFIG_FILE}")
    print("  Edit paths in the config to add/remove files.")


def daemon_mode(cfg):
    interval = cfg.get("schedule_hours", 24) * 3600
    print(f"[+] ConfigBackup daemon — backing up every {cfg['schedule_hours']}h")
    while True:
        print(f"\n[{datetime.now().isoformat()}] Running backup...")
        backup(cfg)
        print(f"  Next backup in {cfg['schedule_hours']}h")
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="ConfigBackup — Config file backup to GitHub")
    parser.add_argument("--init", action="store_true", help="Interactive setup")
    parser.add_argument("--daemon", action="store_true", help="Run on schedule")
    parser.add_argument("--version", action="store_true", help="Show version")
    args = parser.parse_args()

    if args.version: print(f"ConfigBackup v{VERSION}"); return
    if args.init: init_config(); return

    cfg = get_config()
    if args.daemon: daemon_mode(cfg)
    else: backup(cfg)


if __name__ == "__main__":
    main()
