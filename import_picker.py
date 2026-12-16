#!/usr/bin/env python3
"""Interactive Windows Google Photos Picker importer. No image server required.

Run on the PC, pick images in a browser, fetch directly from Google over HTTPS,
then write monochrome JPEGs into the Kindle's photo folder (E: drive).
No OAuth tokens or Google credentials are ever written to the Kindle.
"""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import webbrowser

API = "https://photospicker.googleapis.com/v1"
SCOPE = "https://www.googleapis.com/auth/photospicker.mediaitems.readonly"
WIDTH = 1072
HEIGHT = 1448
MAX_BYTES = 40 * 1024 * 1024


def seconds(duration, default):
    if not duration:
        return default
    match = re.fullmatch(r"(\d+(?:\.\d+)?)s", duration)
    if not match:
        return default
    return float(match.group(1))


def api_json(session, method, url, **kwargs):
    response = session.request(method, url, timeout=45, **kwargs)
    response.raise_for_status()
    return response.json() if response.content else {}


def list_picked_items(session, session_id):
    token = None
    while True:
        params = {"sessionId": session_id, "pageSize": 100}
        if token:
            params["pageToken"] = token
        data = api_json(session, "GET", API + "/mediaItems", params=params)
        for item in data.get("mediaItems", []):
            yield item
        next_token = data.get("nextPageToken")
        if not next_token:
            return
        if next_token == token:
            raise RuntimeError("Google returned a repeated pagination token")
        token = next_token


def prepare_jpeg(raw):
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(raw)) as photo:
        photo = ImageOps.exif_transpose(photo)
        photo = photo.convert("RGB")
        # Contain (don't crop) and letterbox to a full-screen e-ink image.
        photo.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (WIDTH, HEIGHT), "white")
        canvas.paste(photo, ((WIDTH - photo.width) // 2, (HEIGHT - photo.height) // 2))
        canvas = ImageOps.grayscale(canvas)
        result = io.BytesIO()
        canvas.save(result, format="JPEG", quality=88, optimize=True)
        return result.getvalue()


def download_image(session, url):
    # Google requires the bearer token even on the baseUrl content request.
    with session.get(url, stream=True, timeout=(15, 120)) as response:
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").lower().startswith("image/"):
            raise ValueError("Google did not return image bytes")
        data = bytearray()
        for chunk in response.iter_content(chunk_size=131072):
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("Image exceeds 40 MiB cap")
        return bytes(data)


def import_selected(session, session_id, folder):
    folder.mkdir(parents=True, exist_ok=True)
    count, ignored, failed = 0, 0, 0
    for item in list_picked_items(session, session_id):
        media = item.get("mediaFile") or {}
        if not media.get("mimeType", "").lower().startswith("image/") or not media.get("baseUrl"):
            ignored += 1
            continue
        identifier = item.get("id")
        if not identifier:
            failed += 1
            continue
        name = hashlib.sha256(identifier.encode("utf-8")).hexdigest()[:32] + ".jpg"
        dest = folder / name
        if dest.exists():
            ignored += 1
            continue
        tmp = folder / (name + ".part")
        try:
            raw = download_image(session, media["baseUrl"] + f"=w{WIDTH}-h{HEIGHT}")
            tmp.write_bytes(prepare_jpeg(raw))
            os.replace(str(tmp), str(dest))
            count += 1
            print("Saved", dest.name)
        except Exception as error:
            failed += 1
            print("Could not import an image:", error, file=sys.stderr)
            try:
                tmp.unlink()
            except FileNotFoundError:
                pass
    return count, ignored, failed


def authorize(client_file):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import AuthorizedSession
    # Short-lived localhost OAuth *callback* only, not a hosted photo server.
    flow = InstalledAppFlow.from_client_secrets_file(str(client_file), scopes=[SCOPE])
    creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True,
                                  authorization_prompt_message="Open this URL to authorize: {url}")
    return AuthorizedSession(creds)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", default=r"E:\extensions\kindle-gphotos\photos",
                        help="Photo cache directory on USB-mounted Kindle")
    parser.add_argument("--credentials", default="client_secret.json",
                        help="Google OAuth Desktop client JSON, stored on your PC")
    parser.add_argument("--timeout", type=int, default=1800,
                        help="Maximum seconds to wait for interactive selection")
    args = parser.parse_args(argv)
    client_file = Path(args.credentials)
    if not client_file.exists():
        parser.error("Missing Google OAuth Desktop client JSON: " + str(client_file))
    if not Path(args.destination).parent.is_dir():
        parser.error("Kindle is not mounted or extension folder absent: " + str(Path(args.destination).parent))
    from PIL import Image  # make dependency errors early and easy to diagnose
    session = authorize(client_file)
    session_id = None
    try:
        picked = api_json(session, "POST", API + "/sessions", json={})
        session_id = picked["id"]
        uri = picked["pickerUri"]
        print("Select photos in Google Photos and click Done:", uri, flush=True)
        webbrowser.open(uri)
        deadline = time.monotonic() + args.timeout
        while True:
            data = api_json(session, "GET", API + "/sessions/" + session_id)
            if data.get("mediaItemsSet"):
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("Picker selection was not completed in time")
            delay = seconds((data.get("pollingConfig") or {}).get("pollInterval"), 5.0)
            delay = max(1.0, min(30.0, delay))
            time.sleep(min(delay, max(0.0, deadline - time.monotonic())))
        downloaded, ignored, failed = import_selected(session, session_id, Path(args.destination))
        print(f"Imported {downloaded} new photos; skipped {ignored}; failed {failed}.")
        return 1 if failed or not (downloaded or ignored) else 0
    finally:
        if session_id:
            try:
                response = session.delete(API + "/sessions/" + session_id, timeout=30)
                response.raise_for_status()
            except Exception as error:
                print("Warning: could not delete Picker session:", error, file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
