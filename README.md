# FindMyMap

Family locations on a raster-tile map (Leaflet 1.9, ES5 JS, no fetch/arrows), viewable from any browser.

    ./start.sh --demo                         # try it with fake data
    ./start.sh                                 # real run; creates .venv, .env and the Apple session if missing

Manual steps:

    .venv/bin/python server.py --demo          # try it with fake data
    export FINDMYMAP_APPLE_ID=you@example.com
    .venv/bin/python login.py                  # once: password + 2FA
    .venv/bin/python server.py --host 0.0.0.0  # prints URL with access key

Uses `pyicloud` (Find My iPhone service, includes Family Sharing devices). `findmy` (FindMy.py) is installed
too but only handles AirTag/OpenHaystack accessories, not people.

## Optional: Google Maps location sharing

Uses the unofficial `locationsharinglib` (no official Google API exists).

1. Make a Google account just for this and have each person share their Google Maps location with it.
2. In a browser logged in to that account, open https://maps.google.com and export cookies as Netscape
   `cookies.txt` (e.g. the "Get cookies.txt LOCALLY" extension) to `google-cookies.txt` in this folder.
3. Add to `.env`:

       FINDMYMAP_GOOGLE_COOKIES=./google-cookies.txt
       FINDMYMAP_GOOGLE_EMAIL=that-account@gmail.com

Cookies expire (weeks to months); the page's status bar says when to re-export.

## License

MIT (see `LICENSE`). Bundled Leaflet 1.9.4 is BSD 2-Clause (`static/vendor/LICENSE-leaflet`).
Map tiles are from OpenStreetMap contributors.
