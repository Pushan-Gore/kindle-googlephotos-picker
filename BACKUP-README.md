# Kindle Google Photos Picker backup

This is the personal, no-server Google Photos Picker importer and Kindle KUAL slideshow.
The `kindle-extension/` folder holds the working on-device scripts, if E: was connected.

Private photos, `client_secret.json`, OAuth tokens, Wi-Fi credentials, FBInk binaries,
and logs are intentionally NOT included. Keep Google OAuth credentials in a separate
secure location, and re-download the appropriate FBInk release when restoring.

The Kindle display interval is set in `kindle-gphotos.sh` via `INTERVAL_SECONDS`.
