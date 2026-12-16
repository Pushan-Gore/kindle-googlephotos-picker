#!/usr/bin/env python3
"""Prepare a Picker session on Windows; the Kindle fetches photos via Wi-Fi.

Browser OAuth on PC, choose photos in Google Photos, store pending selection
OAuth refresh credentials in the USB-mounted Kindle extension for one import.
A persistent hosted service is not used. Credentials on Kindle are sensitive.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import webbrowser

from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import AuthorizedSession

from import_picker import API, SCOPE, api_json


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--credentials', default='client_secret.json')
    parser.add_argument('--destination', default=r'E:\extensions\kindle-gphotos')
    args = parser.parse_args(argv)
    dest = Path(args.destination)
    if not dest.is_dir():
        parser.error('Missing Kindle extension folder: ' + str(dest))
    data = json.loads(Path(args.credentials).read_text(encoding='utf-8'))
    desktop = data.get('installed') or {}
    if not desktop.get('client_id') or not desktop.get('client_secret'):
        parser.error('Use Google OAuth Desktop app client JSON, not a web client')
    flow = InstalledAppFlow.from_client_secrets_file(args.credentials, scopes=[SCOPE])
    credentials = flow.run_local_server(host='127.0.0.1', port=0,
                                        open_browser=True, access_type='offline',
                                        prompt='consent')
    if not credentials.refresh_token:
        raise RuntimeError('Google did not return a refresh token; retry OAuth consent')
    session = AuthorizedSession(credentials)
    selected = api_json(session, 'POST', API + '/sessions', json={})
    if not selected.get('id') or not selected.get('pickerUri'):
        raise RuntimeError('Unexpected Google Picker session response')
    payload = {
        'session_id': selected['id'],
        'client_id': desktop['client_id'],
        'client_secret': desktop['client_secret'],
        'refresh_token': credentials.refresh_token,
    }
    path = dest / 'pending-picker.json'
    # Write atomically; Windows removable drives may not honor Unix permissions.
    temp = dest / 'pending-picker.json.part'
    try:
        temp.write_text(json.dumps(payload), encoding='utf-8')
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
    (dest / 'picker-url.txt').write_text(selected['pickerUri'] + '\n', encoding='utf-8')
    print('\nPicker session created. Choose photos and click Done:')
    print(selected['pickerUri'])
    webbrowser.open(selected['pickerUri'])
    print('\nAfter clicking Done, safely eject Kindle from E: and disconnect it.')
    print('Connect Kindle to your saved Wi-Fi, then KUAL -> Import selected photos from Google.')
    print('Image bytes download from Google to Kindle, not through Windows.')
    print('WARNING: pending-picker.json contains your Google refresh token; secure the Kindle.')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print('ERROR:', error, file=sys.stderr)
        sys.exit(1)
