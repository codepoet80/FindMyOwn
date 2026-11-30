# FindMyMap

Family location map: a stdlib Python server plus one static Leaflet page. Shows people's iPhones
(iCloud Find My via `pyicloud`) and optionally Google Maps location sharing. Must work on very old
browsers (HP webOS TouchPad, ES5 only, raster tiles).

This project lives under `/opt/homebrew/var/www/` but is **not** Homebrew. Ignore the parent
`/opt/homebrew` `CLAUDE.md`/`AGENTS.md` rules here (no `brew lgtm`, etc.).

## Layout

- `server.py`: serves `static/` and `/api/locations` (JSON). Polls every 60s; keeps last good data per source.
- `login.py`: one-off interactive Apple login (password + 2FA). `--check` exits 0 if the saved session works.
- `start.sh`: creates `.venv`, `.env` and the Apple session if missing, then runs the server on `0.0.0.0`.
- `static/index.html`: the page. **ES5 only**: `var`, `function`, `XMLHttpRequest`; no arrows, `let`, `fetch`.
- `static/vendor/`: bundled Leaflet 1.9.4 (BSD-2). Tiles are OpenStreetMap raster.
- `.env` (git-ignored): `FINDMYMAP_APPLE_ID`, `FINDMYMAP_TOKEN` (auto-generated), optional `FINDMYMAP_DEVICE_CLASSES`
  (default `iPhone`), `FINDMYMAP_GOOGLE_COOKIES`, `FINDMYMAP_GOOGLE_EMAIL`. See `.env.example`.

## Running

- Normal: `./start.sh` (add `--demo` for fake data, `--port N` for another port).
- Runs at login as a LaunchAgent, `~/Library/LaunchAgents/local.findmymap.plist` (label `local.findmymap`).
  Restart after changes: `launchctl kickstart -k gui/$(id -u)/local.findmymap`. Log: `server.log`.
- After editing `server.py` the service must be restarted; `static/` changes only need a page reload.

## Gotchas learned the hard way

- **Apple login needs a real terminal.** It prompts for a password and a 2FA code, so it can't run through
  Claude Code's `!` prefix or any non-interactive shell (no stdin). Ask the user to run `./start.sh` themselves.
- **Apple changed its auth reply.** Trusted phone numbers now sit under `phoneNumberVerification`, not at the
  top level, and the device prompt may never arrive. `login.py` reads the nested key and offers `s` (SMS)
  and `r` (resend). pyicloud is unofficial and may break again.
- **Session expiry.** The `X-APPLE-WEBAUTH-HSA-TRUST` cookie (about 90 days) sets the hard limit. The server
  reports it as `apple_expires` and the page warns for the last 7 days. Google cookies are an exported file that
  never renews; `google_expires` is the earliest login cookie. A background service cannot re-login: it shows an
  error and the user must run `./start.sh`.
- **Google sharing is unofficial** (`locationsharinglib`, cookies from a dedicated throwaway account). Expect
  breakage. Devices without a location are skipped.
- **Old touch browsers.** When `ontouchstart` exists but `PointerEvent` doesn't, the page disables Leaflet's own
  touch handlers and uses a small custom pan/pinch/double-tap handler (`?touch=js` forces it for testing).
  Never tested outside the user's real TouchPad; keep changes ES5 and avoid `preventDefault` on `touchstart`
  (it breaks taps on markers and buttons).
- **Access key.** The server binds to all interfaces over plain HTTP; `/api/locations` needs `?key=<token>`.
  Never expose it to the internet; suggest a VPN such as Tailscale. Do not log or paste the real token.

## Source control rules

- Remote: `origin` = `https://github.com/codepoet80/FindMyOwn.git` (public). Default branch `main`. MIT licensed.
- **Git identity must be the GitHub noreply address**, set in this repo's local config. Never commit without
  checking `git config user.name user.email`, and never let git fall back to the system account or hostname.
- Never commit or stage secrets: `.env`, `.session/`, `google-cookies*.txt`, `*.cookiejar`, `server.log`,
  `.venv/`. Before staging, check `git status --ignored`.
- No `Co-Authored-By` or other AI attribution lines in commits. Commit and push only when asked, and run
  `git ls-remote origin` immediately before claiming anything about what is or isn't public.
- Don't put personal details (real name, hostname, Apple ID, addresses, tokens) in files, commits or issues.
