#!/usr/bin/env python3
"""On-Kindle Picker downloader using Python 3 stdlib, no PC or server running."""
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler

API = 'https://photospicker.googleapis.com/v1'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
MAX_BYTES = 40 * 1024 * 1024
W, H = 1072, 1448


class CheckedRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_url(url):
    p = urlsplit(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password:
        raise ValueError('Refusing non-HTTPS URL')
    host = p.hostname.lower()
    if not (host == 'googleusercontent.com' or host.endswith('.googleusercontent.com')
            or host == 'ggpht.com' or host.endswith('.ggpht.com')):
        raise ValueError('Refusing media URL from unexpected host')


def request(url, token=None, data=None, method=None, read_limit=MAX_BYTES):
    headers = {'User-Agent': 'KindleGphotosPicker/2.0'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if data is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
        data = urlencode(data).encode('utf-8')
    opener = build_opener(CheckedRedirects(), HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(Request(url, data=data, headers=headers, method=method), timeout=60) as resp:
        chunks, length = [], 0
        while True:
            chunk = resp.read(131072)
            if not chunk:
                break
            length += len(chunk)
            if length > read_limit:
                raise ValueError('Response exceeded size cap')
            chunks.append(chunk)
        return b''.join(chunks)


def json_request(url, token=None, data=None, method=None):
    return json.loads(request(url, token=token, data=data, method=method,
                              read_limit=4 * 1024 * 1024).decode('utf-8'))


def refresh_token(pending):
    response = json_request(TOKEN_URL, data={
        'client_id': pending['client_id'],
        'client_secret': pending['client_secret'],
        'refresh_token': pending['refresh_token'],
        'grant_type': 'refresh_token',
    }, method='POST')
    if not response.get('access_token'):
        raise ValueError('Refresh response contained no access token')
    return response['access_token'], time.monotonic() + int(response.get('expires_in', 3600))


def google_json(url, auth):
    if time.monotonic() > auth['expiry'] - 120:
        auth['token'], auth['expiry'] = refresh_token(auth['pending'])
    return json_request(url, token=auth['token'])


def images(auth, session_id):
    from urllib.parse import urlencode
    page_token = None
    while True:
        args = {'sessionId': session_id, 'pageSize': 100}
        if page_token:
            args['pageToken'] = page_token
        data = google_json(API + '/mediaItems?' + urlencode(args), auth)
        for entry in data.get('mediaItems', []):
            yield entry
        next_page = data.get('nextPageToken')
        if not next_page:
            return
        if next_page == page_token:
            raise ValueError('Repeated Google pagination token')
        page_token = next_page


def jpeg_or_png(raw):
    if raw.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    raise ValueError('Google returned an image format Kindle FBInk may not support')


def sync(pending_path):
    pending = json.loads(pending_path.read_text('utf-8'))
    for required in ('session_id', 'client_id', 'client_secret', 'refresh_token'):
        if not pending.get(required):
            raise ValueError('Pending Picker configuration is incomplete')
    auth = {'pending': pending}
    auth['token'], auth['expiry'] = refresh_token(pending)
    ident = pending['session_id']
    import urllib.parse
    status = google_json(API + '/sessions/' + urllib.parse.quote(ident, safe=''), auth)
    if not status.get('mediaItemsSet'):
        raise ValueError('Selection not completed. In Google Photos Picker click Done first.')
    photos = pending_path.parent / 'photos'
    photos.mkdir(exist_ok=True)
    saved, skipped, failed = 0, 0, 0
    for item in images(auth, ident):
        media = item.get('mediaFile') or {}
        if not media.get('mimeType', '').lower().startswith('image/') or not media.get('baseUrl') or not item.get('id'):
            skipped += 1
            continue
        name = hashlib.sha256(item['id'].encode('utf-8')).hexdigest()[:32]
        if (photos / (name + '.jpg')).exists() or (photos / (name + '.png')).exists():
            skipped += 1
            continue
        try:
            url = media['baseUrl'] + '=w%d-h%d' % (W, H)
            check_url(url)
            if time.monotonic() > auth['expiry'] - 120:
                auth['token'], auth['expiry'] = refresh_token(pending)
            content = request(url, token=auth['token'])
            extension = jpeg_or_png(content)
            temp = photos / (name + '.part')
            temp.write_bytes(content)
            os.replace(str(temp), str(photos / (name + extension)))
            saved += 1
            print('Saved', name + extension, flush=True)
        except Exception as error:
            failed += 1
            print('Photo import failed:', error, file=sys.stderr)
            try:
                temp.unlink()
            except (NameError, FileNotFoundError):
                pass
    if failed:
        raise RuntimeError('%d photos failed; retry import before deleting session' % failed)
    # Finish and revoke the session only after successful import. Refresh token
    # credentials are erased from the Kindle at end of successful import.
    if time.monotonic() > auth['expiry'] - 120:
        auth['token'], auth['expiry'] = refresh_token(pending)
    request(API + '/sessions/' + urllib.parse.quote(ident, safe=''), token=auth['token'], method='DELETE', read_limit=1024)
    pending_path.unlink()
    try:
        (pending_path.parent / 'picker-url.txt').unlink()
    except FileNotFoundError:
        pass
    print('Imported %d images, skipped %d; OAuth token removed from Kindle' % (saved, skipped))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(sync(Path(__file__).resolve().parent / 'pending-picker.json'))
    except Exception as exc:
        print('Picker sync failed:', exc, file=sys.stderr)
        sys.exit(1)
