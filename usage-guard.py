#!/usr/bin/env python3
"""Usage guard for Claude Code (PreToolUse hook).

Reads the rate limits that statusline-usage.py saved to ~/.claude/usage/latest.json.
If a window is at or above the threshold, sleeps inside this process until the
window resets, then lets the tool call through. Nothing runs while it sleeps,
so no tokens are spent.

Fails open: if the file is missing, stale, or has no rate limits, the tool call
goes through untouched.

Environment variables
  CLAUDE_USAGE_PAUSE_PERCENT  threshold in percent (default 90)
  CLAUDE_USAGE_GUARD=off      disable the guard
  CLAUDE_USAGE_DIR            where latest.json lives (default ~/.claude/usage)

The hook timeout in settings.json must be longer than the longest wait.
"""
import json
import os
import sys
import time
from datetime import datetime

USAGE_DIR = os.path.expanduser(os.environ.get("CLAUDE_USAGE_DIR", "~/.claude/usage"))
LATEST = os.path.join(USAGE_DIR, "latest.json")
LOG = os.path.join(USAGE_DIR, "guard.log")
STALE_SECONDS = 30 * 60
MARGIN_SECONDS = 30
POLL_SECONDS = 60
# The weekly window can be days away. Only wait for it when the reset is near.
WEEKLY_MAX_WAIT_SECONDS = 6 * 60 * 60


def log(line):
    try:
        os.makedirs(USAGE_DIR, exist_ok=True)
        with open(LOG, "a") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {line}\n")
    except OSError:
        pass


def load_latest():
    try:
        with open(LATEST) as f:
            data = json.load(f)
        if time.time() - float(data.get("written_at", 0)) > STALE_SECONDS:
            return None
        rate_limits = data.get("rate_limits")
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return rate_limits if isinstance(rate_limits, dict) and rate_limits else None


def blocking_window(rate_limits, threshold):
    """Return (name, used_percentage, resets_at) for the window to wait on, or None."""
    now = time.time()
    for name in ("five_hour", "seven_day"):
        window = rate_limits.get(name)
        if not isinstance(window, dict):
            continue
        try:
            used = float(window.get("used_percentage"))
            resets_at = float(window.get("resets_at"))
        except (TypeError, ValueError):
            continue
        if used < threshold or resets_at <= now:
            continue
        if name == "seven_day" and resets_at - now > WEEKLY_MAX_WAIT_SECONDS:
            continue
        return name, used, resets_at
    return None


def main():
    try:
        json.load(sys.stdin)
    except ValueError:
        pass
    if os.environ.get("CLAUDE_USAGE_GUARD", "on").lower() in ("off", "0", "false"):
        return 0
    try:
        threshold = float(os.environ.get("CLAUDE_USAGE_PAUSE_PERCENT", "90"))
    except ValueError:
        threshold = 90.0

    rate_limits = load_latest()
    if not rate_limits:
        return 0
    target = blocking_window(rate_limits, threshold)
    if not target:
        return 0

    name, used, resets_at = target
    label = "5-hour" if name == "five_hour" else "weekly"
    started = time.time()
    reset_text = datetime.fromtimestamp(resets_at).strftime("%H:%M")
    log(f"pause start window={name} used={used:.1f}% threshold={threshold:.0f}% resets_at={reset_text}")
    print(f"[usage-guard] {label} usage is at {used:.0f}%. Waiting until it resets at {reset_text}.",
          file=sys.stderr)

    deadline = resets_at + MARGIN_SECONDS
    while time.time() < deadline:
        time.sleep(min(POLL_SECONDS, max(1, deadline - time.time())))
        fresh = load_latest()
        if fresh and not blocking_window(fresh, threshold):
            break

    waited_min = (time.time() - started) / 60
    log(f"pause end waited={waited_min:.1f}min")
    print(json.dumps({
        "systemMessage": f"usage-guard: {label} usage was at {used:.0f}%, "
                         f"so waited {waited_min:.0f} min for the {reset_text} reset. Resuming."
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
