#!/usr/bin/env python3
"""Minimal Claude Code status line that also saves rate limits for usage-guard.py.

Claude Code passes rate_limits only to the status line command, not to hooks.
This script writes them to ~/.claude/usage/latest.json and prints "5h 42% | 7d 12%".

If you already have a status line, keep it and copy write_latest() into it.
"""
import json
import os
import sys
import time

USAGE_DIR = os.path.expanduser(os.environ.get("CLAUDE_USAGE_DIR", "~/.claude/usage"))
LATEST = os.path.join(USAGE_DIR, "latest.json")


def write_latest(data):
    rate_limits = data.get("rate_limits")
    if not isinstance(rate_limits, dict) or not rate_limits:
        return
    os.makedirs(USAGE_DIR, exist_ok=True)
    tmp = f"{LATEST}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w") as f:
            json.dump({"written_at": int(time.time()), "rate_limits": rate_limits}, f)
        os.replace(tmp, LATEST)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        print("usage n/a")
        return 0
    try:
        write_latest(data)
    except Exception:
        pass
    rate_limits = data.get("rate_limits") if isinstance(data.get("rate_limits"), dict) else {}
    parts = []
    for name, label in (("five_hour", "5h"), ("seven_day", "7d")):
        window = rate_limits.get(name)
        if not isinstance(window, dict):
            continue
        try:
            parts.append(f"{label} {float(window.get('used_percentage')):.0f}%")
        except (TypeError, ValueError):
            continue
    print(" | ".join(parts) or "usage n/a")
    return 0


if __name__ == "__main__":
    sys.exit(main())
