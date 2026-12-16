# No-server Google Photos Picker + hourly Kindle slideshow

This is a **drop-in modification** of `mattzzw/kindle-gphotos` for Kindle Paperwhite 10th Generation (PW4) running KUAL. It does **not** need an always-on PC, hosted server, or Google credentials on Kindle.

**Start here for your requested direct mode:** go to [Alternative: direct Google Photos Picker downloads on the Kindle over Wi-Fi](#alternative-direct-google-photos-picker-downloads-on-the-kindle-over-wi-fi-experimental). That method downloads photo bytes from Google's servers directly to Kindle, though it temporarily stores a Google OAuth refresh credential on Kindle. The Windows USB import below is the fallback if Kindle Python 3 or current TLS support is unavailable.

## Important Google API limitation

The retired Google Photos Library `photoslibrary.readonly` scope cannot read existing personal albums since March 31, 2025. The replacement Picker API intentionally requires you to **select** photos during an interactive Picker session. Picker `baseUrl` content URLs only work temporarily (up to 60 minutes) and cannot be reused to get new random pictures forever. The importer obtains the photos **directly from Google** to the Kindle over USB at import time. Afterward the Kindle rotates that offline set every 3600 seconds, waking via `rtcwake`. This meets *no server*, but **does not automatically sync newly added Google Photos**: rerun import to add new photos.

## Prerequisites

- Jailbroken Kindle Paperwhite 10th Gen with KUAL, FBInk, and an `rtcwake` binary providing wake from suspend on your firmware. FBInk and timed wake are **not verified** on your device.
- The Kindle should be mounted as `E:` on Windows. Your existing download may remain at `C:\Users\pushangore\Downloads\kindle-gphotos-master\kindle-gphotos-master`; these replacement files live in this package.
- Windows Python 3.10 or newer and internet access during photo selection/import, and a Google Account with Photos.
- A Google Cloud project: enable **Google Photos Picker API** (not Photos Library API), configure OAuth consent screen with your account as a test user when applicable, and create OAuth **Desktop app** client credentials. Download JSON as `client_secret.json` to your **Windows working directory** (not to the Kindle). Google may require verification for broader/public use.

## Installation, with Kindle currently mounted as E:

1. Extract this package to a new Windows folder. Double-click `install-to-kindle.cmd`. It copies only the Kindle KUAL files to `E:\extensions\kindle-gphotos\`. You do not need to overwrite or use the original `wifi.sh`, and you do not need Kindle Python.
2. Place your OAuth Desktop app JSON in the extracted folder as `client_secret.json` **on Windows only**.
3. Open Windows Terminal / Command Prompt in that folder:

   ```bat
   py -m pip install -r requirements-picker.txt
   py import_picker.py --credentials client_secret.json --destination "E:\extensions\kindle-gphotos\photos"
   ```

4. In your Windows browser, approve Google OAuth, select as many photos as you want in Google Photos Picker, and click **Done**. The program downloads and resizes all selected **images** (videos are skipped), printing a count. It names them by hash to deduplicate, outputs 1072x1448 grayscale JPEGs, and stores them directly on the Kindle. Repeat later to add more images. Do not unplug the Kindle while copying.
5. Safely eject Kindle from Windows and disconnect USB. Launch **KUAL -> Google Photos Slideshow -> Start hourly photo frame**.
6. Photos should display in deterministic rotation once per hour. `gphotos.log` on the Kindle's visible USB root contains feedback. The slideshow stops the Kindle GUI to avoid redraws, so **the KUAL Stop action may not be accessible after you start**. Reboot the Kindle to restore normal operation, or use USBNetwork/SSH to run `stop.sh` if configured. If timed wake fails or the device reboots, there is no automatic start after reboot; start in KUAL again.

## Wi-Fi details

The Kindle display loop works offline; `wifi.sh` is not run. Thus your Wi-Fi network/password is intentionally **not embedded** in these files. Windows internet access is used for Google OAuth and Picker downloads. The Kindle can stay in airplane mode during the slideshow.

## Limitations / troubleshooting

- It is not possible under the Picker API to programmatically pick arbitrary new existing Google Photos photos without your interaction. This project makes an **offline copy of chosen photos** in Kindle storage; it is not a cloud-live stream.
- `rtcwake -d /dev/rtc0 -m mem -s 3600` requires working firmware support and can be blocked by Kindle power management. Test with a few images before leaving the frame unattended. `Kindle Paperwhite 10th Gen` was not supported in the upstream README (PW2/PW3) and this variant is **not device-tested**.
- If Google OAuth is in Testing mode, authorization/refresh tokens may expire and need renewed consent. This importer requests new OAuth access for each manual import and does not store a refresh token file.
- When KUAL launches the slideshow, the GUI is stopped to avoid screen redraw, so KUAL may not be accessible until reboot. You can reconnect via USBNetwork/SSH to run `sh /mnt/us/extensions/kindle-gphotos/stop.sh` if configured. A hardware reboot restores the regular UI if powerd survives. **Do not start a slideshow until you know your recovery method**.
- Ensure `fbink` is installed on your Kindle. Images are already converted to JPEG by Windows; no PIL, Google modules, or Python are required on Kindle.
- If your actual display dimensions/rotation differ, adjust `WIDTH`/`HEIGHT` in `import_picker.py`, then reimport (existing files need to be removed before re-import; keep backups).

Google docs: https://developers.google.com/photos/picker/guides/get-started-picker ; https://developers.google.com/photos/picker/guides/sessions ; https://developers.google.com/photos/picker/guides/media-items ; https://developers.google.com/photos/overview/configure-your-app

## Alternative: direct Google Photos Picker downloads on the Kindle over Wi-Fi (experimental)

The USB transfer approach above is simpler and fully tested in the local Python harness. For an actual **Kindle-to-Google Photos download**, this bundle also has a second, experimental path. It is not a cloud-live stream either: Google requires a fresh user-initiated Picker selection when adding photos, and Picker content URLs last approximately 60 minutes.

1. Ensure your Kindle has a working **Python 3** interpreter, TLS root certificates, and **FBInk** (the upstream's MRPI Python package may be Python 2; check explicitly). Configure your Kindle's Wi-Fi network through its regular Settings interface *before* launching the importer; the network credentials are not embedded in code. The Kindle must have a successful Wi-Fi connection to Google.
2. While your Kindle is USB-mounted as `E:`, install the KUAL files (`install-to-kindle.cmd`) and place your downloaded **Desktop OAuth client JSON** on Windows as `client_secret.json`.
3. In Windows Command Prompt in the extracted bundle folder, run:

   ```bat
   py -m pip install -r requirements-picker.txt
   py prepare_direct_picker.py --credentials client_secret.json --destination "E:\extensions\kindle-gphotos"
   ```

   This runs the OAuth *loopback callback* briefly on **your own Windows computer**. It is not a hosted server, proxy, or an always-on machine. It opens Google's Picker URL; select images and click **Done**. The program places a session ID and an OAuth refresh token into `E:\extensions\kindle-gphotos\pending-picker.json` but transfers **no photo bytes**.
4. Safely eject/disconnect the Kindle (do not leave USB mass storage mounted). In KUAL choose **Google Photos Slideshow -> Import selected photos from Google**. Kindle connects with its saved Wi-Fi settings, refreshes the Google token, checks the completed Picker session, and downloads images directly over HTTPS from Google's media host to its own `photos/` folder, skipping videos. It deletes the Picker session and the temporary OAuth refresh credential when successful.
5. View `gphotos.log` on the Kindle USB root after import to check success. Once successful, select **Start hourly photo frame**. The display loop runs offline, changes the image every 3600 seconds, and uses `rtcwake` to wake the device.

**Security:** Until the import succeeds, `pending-picker.json` has your Google OAuth refresh token and Desktop OAuth client secret. Treat it as a password; do not share your Kindle USB storage or the file. If import fails, remove the pending file yourself once done troubleshooting and revoke the Google account's application access if the file was exposed. It is not necessary to copy the Wi-Fi password into any shell script.

**Limitations of direct mode:** Python 3 may not exist on the Kindle, its old TLS/OpenSSL may reject Google, Google OAuth refresh grants may expire in Testing mode, Google may expire Picker sessions and base URLs during a long selection/import, and raw Google JPEG/PNG files can display differently than the resized grayscale Windows imports. If these occur, use the offline USB import alternative. The direct mode has not been end-to-end tested against your actual Kindle or live Google account.
