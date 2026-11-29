#!/usr/bin/env python3
"""Send one or more tasks to the Muse agent through a running MuseBridge, all at once.

Made for a local agent such as Claude Code acting as the "director": it writes the
task, this script opens one muse.ai conversation per task in parallel and prints
Muse's replies.

    python tools/muse_send.py --account work "task one" "task two"
    python tools/muse_send.py --account work --file tasks.md      # tasks split by a line "---"

--account pins every task to one account (its id or label). Use it for tasks that
need that account's own connectors or memory; without it the pool picks any account.

A reply only tells you Muse got the task: it often answers "on it" and keeps
working. Check the result itself (the file it should write, the image it should
send), not the wording of the reply.

Standard library only. The API key is read from --key, $MUSE2API_KEY or data/api_key.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def api_key(cli: str | None) -> str:
    if cli:
        return cli
    if os.environ.get("MUSE2API_KEY"):
        return os.environ["MUSE2API_KEY"]
    path = ROOT / "data" / "api_key"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    sys.exit("no API key: pass --key, set MUSE2API_KEY or start the bridge once")


def send(base: str, key: str, account: str | None, task: str, timeout: float) -> dict:
    body = {"model": "muse-chat", "stream": False,
            "messages": [{"role": "user", "content": task}]}
    if account:
        body["user"] = f"acc:{account}"
    req = urllib.request.Request(
        f"{base.rstrip('/')}/v1/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        reply = data["choices"][0]["message"]["content"]
        ok = True
    except urllib.error.HTTPError as exc:
        reply = exc.read().decode("utf-8", "replace")[:500]
        ok = False
    except Exception as exc:  # noqa: BLE001
        reply = f"{type(exc).__name__}: {exc}"
        ok = False
    return {"ok": ok, "seconds": round(time.monotonic() - started, 1), "reply": reply}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tasks", nargs="*", help="task texts, one conversation each")
    ap.add_argument("--file", help="read tasks from a file, separated by lines of ---")
    ap.add_argument("--account", help="pin every task to this account id or label")
    ap.add_argument("--base", default=os.environ.get("MUSE2API_BASE", "http://127.0.0.1:18610"))
    ap.add_argument("--key")
    ap.add_argument("--timeout", type=float, default=600)
    ap.add_argument("--json", action="store_true", help="print results as JSON")
    args = ap.parse_args()

    tasks = list(args.tasks)
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
        tasks += [t.strip() for t in text.split("\n---\n") if t.strip()]
    if not tasks:
        ap.error("give at least one task")

    key = api_key(args.key)
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        results = list(pool.map(lambda t: send(args.base, key, args.account, t, args.timeout), tasks))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for i, r in enumerate(results, 1):
            print(f"== task {i} ({'ok' if r['ok'] else 'FAILED'}, {r['seconds']} s)")
            print(r["reply"].strip())
    sys.exit(0 if all(r["ok"] for r in results) else 1)


if __name__ == "__main__":
    main()
