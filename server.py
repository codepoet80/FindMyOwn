#!/usr/bin/env python3
"""Tiny stdlib web server: serves static/ and /api/locations (JSON).

Env: FINDMYMAP_APPLE_ID  Apple ID (omit with --demo)
     FINDMYMAP_TOKEN     shared secret; required when binding beyond localhost
     FINDMYMAP_GOOGLE_COOKIES  optional: Netscape cookies.txt from a Google account that
                         people share their Google Maps location with
     FINDMYMAP_GOOGLE_EMAIL    that Google account's address
     FINDMYMAP_DEVICE_CLASSES  comma list of Apple deviceClass values to show
                         (default "iPhone"; others seen: iPad, Watch, MacBookPro, Accessory)
"""
import argparse, glob, http.cookiejar, json, os, secrets, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
SESSION_DIR = os.path.join(ROOT, ".session")
REFRESH_SECONDS = 60
GOOGLE_LOGIN_COOKIES = ("SID", "HSID", "SSID", "APISID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID")

state = {"devices": [], "updated": None, "error": None, "apple_expires": None, "google_expires": None}


def demo_devices():
    t = time.time()
    return [
        {"name": "Mum's iPhone", "lat": 51.5074, "lon": -0.1278, "battery": 0.82, "ts": t},
        {"name": "Dad's iPhone", "lat": 51.5155, "lon": -0.0922, "battery": 0.45, "ts": t},
        {"name": "Kid's iPad", "lat": 51.4975, "lon": -0.1357, "battery": 0.2, "ts": t},
    ]


def icloud_devices(api):
    out = []
    classes = os.environ.get("FINDMYMAP_DEVICE_CLASSES", "iPhone").split(",")
    for d in api.devices:
        if d.data.get("deviceClass") not in classes:
            continue
        loc = d.location
        if not loc or loc.get("latitude") is None:
            continue
        batt = d.data.get("batteryLevel")
        out.append({
            "name": d.data.get("name") or d.name,
            "lat": loc["latitude"], "lon": loc["longitude"],
            "accuracy": loc.get("horizontalAccuracy"),
            "battery": batt,
            "ts": (loc.get("timeStamp") or 0) / 1000.0,
        })
    return out


def google_people(service):
    return [{
        "name": p.nickname or p.full_name,
        "lat": p.latitude, "lon": p.longitude,
        "accuracy": p.accuracy,
        "battery": p.battery_level / 100.0 if p.battery_level is not None else None,
        "ts": int(p.timestamp) / 1000.0,
    } for p in service.get_shared_people()]


def poll(demo):
    api = google = None
    google_cookies = os.environ.get("FINDMYMAP_GOOGLE_COOKIES")
    sources = {"apple": [], "google": []}  # last good data per source
    while True:
        errors = []
        try:
            if demo:
                sources["apple"] = demo_devices()
            else:
                if api is None:
                    from pyicloud import PyiCloudService
                    api = PyiCloudService(os.environ["FINDMYMAP_APPLE_ID"], cookie_directory=SESSION_DIR, with_family=True)
                    if api.requires_2fa or api.requires_2sa:
                        api = None
                        raise RuntimeError("Apple session expired: run login.py again")
                sources["apple"] = icloud_devices(api)
        except Exception as e:  # keep serving the last good data
            api = None
            errors.append("Apple: %s" % e)
        if google_cookies and not demo:
            try:
                if google is None:
                    from locationsharinglib import Service
                    google = Service(cookies_file=google_cookies, authenticating_account=os.environ.get("FINDMYMAP_GOOGLE_EMAIL", "unknown@gmail.com"))
                sources["google"] = google_people(google)
            except Exception as e:
                google = None
                errors.append("Google: %s (re-export the cookies file?)" % e)
        try:
            # The HSA-TRUST cookie is what proves this machine passed 2FA; when it lapses, login.py is needed again.
            for path in glob.glob(os.path.join(SESSION_DIR, "*.cookiejar")):
                jar = http.cookiejar.LWPCookieJar(path)
                jar.load(ignore_discard=True, ignore_expires=True)
                state["apple_expires"] = next((c.expires for c in jar if c.name == "X-APPLE-WEBAUTH-HSA-TRUST"), None)
            # Google signs the account out when the first login cookie lapses; the exported file never renews.
            if google_cookies and os.path.exists(google_cookies):
                jar = http.cookiejar.MozillaCookieJar(google_cookies)
                jar.load(ignore_discard=True, ignore_expires=True)
                state["google_expires"] = min((c.expires for c in jar if c.name in GOOGLE_LOGIN_COOKIES and c.expires), default=None)
        except Exception as e:
            errors.append("Cookie expiry: %s" % e)
        state["devices"] = sources["apple"] + sources["google"]
        state["updated"] = time.time()
        state["error"] = "; ".join(errors) or None
        if errors:  # reaches server.log, so failures (e.g. after a reboot) can be diagnosed later
            print(time.strftime("%Y-%m-%d %H:%M:%S"), state["error"], flush=True)
        time.sleep(REFRESH_SECONDS)


def make_handler(token):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=os.path.join(ROOT, "static"), **k)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/api/locations":
                if token and parse_qs(u.query).get("key", [""])[0] != token:
                    return self.send_error(403)
                body = json.dumps(state).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                super().do_GET()
    return H


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--demo", action="store_true", help="fake data, no Apple login")
    a = p.parse_args()
    if not a.demo and not os.environ.get("FINDMYMAP_APPLE_ID"):
        sys.exit("Set FINDMYMAP_APPLE_ID (or use --demo)")
    token = os.environ.get("FINDMYMAP_TOKEN")
    if a.host not in ("127.0.0.1", "localhost") and not token:
        token = secrets.token_urlsafe(16)
        print("Non-local bind: generated access token (set FINDMYMAP_TOKEN to keep it stable)")
    threading.Thread(target=poll, args=(a.demo,), daemon=True).start()
    print("Open http://%s:%d/%s" % (a.host, a.port, "?key=" + token if token else ""))
    ThreadingHTTPServer((a.host, a.port), make_handler(token)).serve_forever()
