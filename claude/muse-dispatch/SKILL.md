---
name: muse-dispatch
description: Send tasks to the user's Muse agent (muse.ai) through a local MuseBridge, several at once, and verify the results. Use when the user wants Claude to hand work to Muse directly (generate images or videos with Muse, have Muse read or write the shared folder, run several Muse jobs in parallel) instead of relaying messages by hand.
---

# Dispatch work to Muse

Claude directs, Muse executes. MuseBridge runs on this machine (default `http://127.0.0.1:18610`) and opens one muse.ai conversation per task.

## Before sending

1. Check the bridge is up: `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:18610/dashboard` gives 200. If not, start it from the repo: `.venv/bin/python -m muse2api` (in the background).
2. Know which account has the user's file connector. List accounts with the admin key (`data/api_key`, never print it): `GET /admin/accounts`. Ask the user once if the labels don't make it obvious.

## Sending

- Tasks that touch the user's files: always pin them to the connector account.
  `python tools/muse_send.py --account <label> "task 1" "task 2" ...`
- Pure image or video jobs need no pin. Prefer the media endpoints, which return the file itself:
  `POST /v1/images/generations` (`model: muse-image`, `size: "16:9"`, `response_format: "url"`), `POST /v1/videos` then poll `GET /v1/videos/{id}`.
- One task per conversation. Write each task so it stands alone: Muse in a new conversation does not see your earlier ones. Say exactly where the output goes and what "done" means.
- Several tasks at once are fine; the bridge opens parallel tabs per account (`MUSE2API_ACCOUNT_MAX_CONCURRENCY`).

## Verifying

- Never treat Muse's reply as proof. It may answer "on it" while still working, or claim success after writing into its own cloud machine instead of the user's.
- Check the result itself: the file exists on this machine with the expected content, or the connector's own log shows the write, or the media file came back with the expected pixels.
- If a result is missing, say so to the user plainly; do not resend the same task blindly, since every send spends the user's Muse quota.

## Limits

- Muse approval cards are auto-denied by the bridge. A task that needs approval will come back without that action.
- Each task costs the user's Muse quota. Do not send test or duplicate tasks without a reason.
