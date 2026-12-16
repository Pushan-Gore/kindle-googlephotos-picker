import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import json

module_path = Path(__file__).resolve().parent.parent / 'sync_picker.py'
spec = importlib.util.spec_from_file_location('sync_picker', module_path)
sync_picker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_picker)


class DirectPickerTests(unittest.TestCase):
    def test_host_validation(self):
        for url in ['https://lh3.googleusercontent.com/x=w1072-h1448', 'https://example.ggpht.com/x=w1-h1']:
            sync_picker.check_url(url)
        for url in ['http://lh3.googleusercontent.com/x', 'https://evil.com/path',
                    'https://googleusercontent.com.evil.com/a', 'https://user:pass@lh3.googleusercontent.com/x']:
            with self.assertRaises(ValueError):
                sync_picker.check_url(url)

    def test_success_cleanup_after_download(self):
        with TemporaryDirectory() as td:
            path = Path(td) / 'pending-picker.json'
            path.write_text(json.dumps(dict(session_id='s1', client_id='id', client_secret='secret', refresh_token='rt')))
            (Path(td) / 'picker-url.txt').write_text('https://picker.example')
            media = [dict(id='img1', mediaFile=dict(mimeType='image/jpeg', baseUrl='https://lh3.googleusercontent.com/p/abc'))]
            with patch.object(sync_picker, 'refresh_token', return_value=('at', 99999999999.0)), \
                 patch.object(sync_picker, 'google_json', return_value={'mediaItemsSet': True}), \
                 patch.object(sync_picker, 'images', return_value=media), \
                 patch.object(sync_picker, 'request', side_effect=[b'\xff\xd8\xffFAKE', b'']):
                self.assertEqual(sync_picker.sync(path), 0)
            self.assertFalse(path.exists())
            self.assertEqual(len(list((Path(td) / 'photos').glob('*.jpg'))), 1)

    def test_unfinished_session_keeps_credentials_for_retry(self):
        with TemporaryDirectory() as td:
            path = Path(td) / 'pending-picker.json'
            path.write_text(json.dumps(dict(session_id='s1', client_id='id', client_secret='secret', refresh_token='rt')))
            with patch.object(sync_picker, 'refresh_token', return_value=('at', 99999999999.0)), \
                 patch.object(sync_picker, 'google_json', return_value={'mediaItemsSet': False}):
                with self.assertRaisesRegex(ValueError, 'click Done'):
                    sync_picker.sync(path)
            self.assertTrue(path.exists())


if __name__ == '__main__':
    unittest.main()
