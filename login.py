#!/usr/bin/env python3
"""One-off interactive Apple login (password + 2FA). Saves a session to .session/.

Set FMM_DEBUG=1 for verbose protocol logging (no passwords are logged).
"""
import getpass, logging, os, sys
from pyicloud import PyiCloudService

if os.environ.get("FMM_DEBUG"):
    logging.basicConfig(level=logging.DEBUG)

here = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(here, ".env")):
    for line in open(os.path.join(here, ".env")):
        if line.startswith("FINDMYMAP_APPLE_ID="):
            os.environ.setdefault("FINDMYMAP_APPLE_ID", line.strip().split("=", 1)[1])
apple_id = os.environ.get("FINDMYMAP_APPLE_ID") or input("Apple ID: ")
if "--check" in sys.argv:  # exit 0 only if the saved session is still trusted
    try:
        sys.exit(0 if PyiCloudService(apple_id, cookie_directory=os.path.join(here, ".session")).devices else 1)
    except Exception:
        sys.exit(1)
try:
    api = PyiCloudService(apple_id, getpass.getpass("Password: "),
                          cookie_directory=os.path.join(here, ".session"))
except Exception as e:
    sys.exit("Login failed: %s: %s" % (type(e).__name__, e))

if api.requires_2fa:
    opts = getattr(api, "_auth_data", {}) or {}
    nested = opts.get("phoneNumberVerification") or {}  # Apple moved the numbers under this key
    phones = opts.get("trustedPhoneNumbers") or nested.get("trustedPhoneNumbers") or []
    print("Apple wants 2FA. A prompt should appear on your trusted Apple devices.")
    print("Trusted phone numbers on file:", [p.get("numberWithDialCode") for p in phones] or "none")
    if not phones:
        print("Diagnostics (no secrets): auth option keys =", sorted(opts))
        print("phoneNumberVerification:", {k: (v if isinstance(v, (bool, int, str)) else type(v).__name__) for k, v in nested.items()})
        print({k: api.data.get(k) for k in ("hsaVersion", "hsaChallengeRequired", "hsaTrustedBrowser")},
              "hsaVersion in dsInfo:", api.data.get("dsInfo", {}).get("hsaVersion"))
    code = input("Enter the 6-digit code, 's' for SMS, or 'r' to ask Apple to resend the device prompt: ").strip()
    while code.lower() == "r":
        api._auth_data = api._get_mfa_auth_options()
        print("Asked Apple to resend. Check your devices.")
        code = input("Code / 's' / 'r': ").strip()
    if code.lower() == "s":
        if not phones:
            sys.exit("No trusted phone numbers available for SMS.")
        phone = phones[0]
        if len(phones) > 1:
            for i, p in enumerate(phones):
                print(i, p.get("numberWithDialCode"))
            phone = phones[int(input("Which number? "))]
        api.session.put(api._auth_endpoint + "/verify/phone",
                        json={"phoneNumber": {"id": phone["id"]}, "mode": "sms"},
                        headers=api._get_auth_headers({"Accept": "application/json"}))
        api._auth_data["mode"] = "sms"
        api._auth_data["trustedPhoneNumber"] = dict(phone, pushMode="sms")
        code = input("SMS code: ").strip()
    if not api.validate_2fa_code(code):
        sys.exit("Bad code")
    api.trust_session()
elif api.requires_2sa:
    sys.exit("Legacy 2-step verification is not supported; enable two-factor auth")
print("Logged in. Devices with locations:", [d.name for d in api.devices])
