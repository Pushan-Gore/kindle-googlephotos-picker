import importlib.util
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

module_path = Path(__file__).resolve().parent.parent / 'import_picker.py'
spec = importlib.util.spec_from_file_location('import_picker', module_path)
imp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imp)


class FakeSession:
    def __init__(self):
        self.calls = []
    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return FakeResponse({
            'mediaItems': [{'id': 'first', 'mediaFile': {'mimeType': 'image/jpeg', 'baseUrl': 'https://example.org/photo'}}],
            'nextPageToken': 'page2'
        } if not kwargs['params'].get('pageToken') else {
            'mediaItems': [{'id': 'video', 'mediaFile': {'mimeType': 'video/mp4', 'baseUrl': 'https://example.org/video'}},
                           {'id': 'second', 'mediaFile': {'mimeType': 'image/png', 'baseUrl': 'https://example.org/second'}}]
        })


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.content = b'{}'
    def raise_for_status(self): pass
    def json(self): return self.payload


class PickerTests(unittest.TestCase):
    def test_pagination_and_skips_videos(self):
        session = FakeSession()
        with TemporaryDirectory() as td:
            with patch.object(imp, 'download_image', return_value=b'image'), patch.object(imp, 'prepare_jpeg', return_value=b'jpeg'):
                self.assertEqual(imp.import_selected(session, 'id42', Path(td)), (2, 1, 0))
                self.assertEqual(len(list(Path(td).glob('*.jpg'))), 2)
                self.assertEqual(imp.import_selected(session, 'id42', Path(td)), (0, 3, 0))
        self.assertTrue(any(call[2]['params'].get('pageToken') == 'page2' for call in session.calls))

    def test_jpeg_dimensions_and_grayscale(self):
        buf = io.BytesIO()
        Image.new('RGB', (2000, 400), 'red').save(buf, format='JPEG')
        processed = imp.prepare_jpeg(buf.getvalue())
        with Image.open(io.BytesIO(processed)) as image:
            self.assertEqual(image.size, (1072, 1448))
            self.assertEqual(image.mode, 'L')

    def test_duration_parser(self):
        self.assertEqual(imp.seconds('3.5s', 10), 3.5)
        self.assertEqual(imp.seconds('garbage', 10), 10)


if __name__ == '__main__':
    unittest.main()
