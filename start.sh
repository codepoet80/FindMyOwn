#!/usr/bin/env bash
# Start FindMyMap, creating the venv, config and Apple session if missing.
# Usage: ./start.sh [--demo] [server.py options, e.g. --port 8765 or --host 127.0.0.1]
set -euo pipefail
cd "$(dirname "$0")"

demo=0
for arg in "$@"; do [[ "$arg" == "--demo" ]] && demo=1; done

if [[ ! -x .venv/bin/python ]]; then
  echo "Creating virtualenv in .venv ..."
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
elif ! .venv/bin/python -c "import pyicloud" &>/dev/null; then
  echo "Installing requirements ..."
  .venv/bin/pip install -q -r requirements.txt
fi

if [[ -f .env ]]; then
  # shellcheck disable=SC1091 # .env is user-created at runtime
  set -a; source .env; set +a
fi

if [[ $demo -eq 0 ]]; then
  if [[ -z "${FINDMYMAP_APPLE_ID:-}" ]]; then
    if [[ -t 0 ]]; then
      read -r -p "Apple ID (saved to .env): " FINDMYMAP_APPLE_ID
      printf 'FINDMYMAP_APPLE_ID=%s\n' "$FINDMYMAP_APPLE_ID" >>.env
      chmod 600 .env
    else
      echo "No config. Create .env containing: FINDMYMAP_APPLE_ID=you@example.com" >&2
      echo "(optional: FINDMYMAP_TOKEN=some-secret to keep the access key stable)" >&2
      exit 1
    fi
  fi
  export FINDMYMAP_APPLE_ID

  if ! .venv/bin/python login.py --check &>/dev/null; then
    if [[ -t 0 ]]; then
      echo "No valid Apple session; logging in ..."
      mkdir -p .session && chmod 700 .session
      .venv/bin/python login.py
    else
      echo "No valid Apple session. Run once interactively: .venv/bin/python login.py" >&2
      exit 1
    fi
  fi
fi

# Binds to all interfaces by default; an explicit --host later in "$@" wins.
if [[ -z "${FINDMYMAP_TOKEN:-}" ]]; then
  FINDMYMAP_TOKEN=$(.venv/bin/python -c "import secrets;print(secrets.token_urlsafe(16))")
  printf 'FINDMYMAP_TOKEN=%s\n' "$FINDMYMAP_TOKEN" >>.env
  chmod 600 .env
fi
export FINDMYMAP_TOKEN
exec .venv/bin/python server.py --host 0.0.0.0 "$@"
