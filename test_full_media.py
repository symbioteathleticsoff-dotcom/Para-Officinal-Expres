from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from acquire_catalogue_media import (
    AcquisitionStop, HTTPStatus, RESERVE, acquire, check_space, validated_file, validated_vector,
)


class FullMediaTests(unittest.TestCase):
    def test_raster_validation_decodes_content(self):
        for fmt, extension in [('PNG', 'png'), ('WEBP', 'webp'), ('BMP', 'bmp')]:
            with self.subTest(fmt=fmt):
                raw = BytesIO()
                Image.new('RGB', (48, 64), 'cyan').save(raw, fmt)
                self.assertEqual(validated_file(raw.getvalue()), (extension, 48, 64))
                with self.assertRaises((OSError, ValueError)):
                    validated_file(raw.getvalue()[:12])

    def test_svg_validation_only_accepts_bounded_document(self):
        image = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 25"/>'
        self.assertEqual(validated_vector(image), ('svg',24,25))
        with self.assertRaises(ValueError):
            validated_vector(b'<!DOCTYPE svg SYSTEM "https://example.com/entity">'+image)

    def test_space_reserve_is_checked_before_writing(self):
        with patch('acquire_catalogue_media.shutil.disk_usage') as disk:
            disk.return_value.free = RESERVE + 19
            with self.assertRaises(AcquisitionStop):
                check_space('.', 20)

    def test_batch_resume_counts_content_duplicates_and_honors_stop(self):
        urls = [f'https://paraofficinal.store/wp-content/uploads/{n}.png' for n in range(5)]
        raw = BytesIO()
        Image.new('RGB',(40,40)).save(raw,'PNG')
        image = raw.getvalue()
        calls = [image,image,HTTPStatus(404),HTTPStatus(429)]
        with TemporaryDirectory() as directory, sqlite3.connect(':memory:') as db:
            root = Path(directory)
            with patch('acquire_catalogue_media.ReviewDownloader.get',side_effect=calls) as fetch, \
                    patch('acquire_catalogue_media.check_space'), redirect_stdout(StringIO()) as output:
                with self.assertRaisesRegex(AcquisitionStop,'429'):
                    acquire(db,root,urls,{'paraofficinal.store'},2,True)
                self.assertEqual(fetch.call_count,4)
                self.assertIn('"batch": 2',output.getvalue())
            self.assertEqual(len(list(root.glob('*.png'))),1)
            failures = dict(db.execute('SELECT original_url,outcome FROM acquisition_metadata'))
            self.assertEqual(list(failures.values()), ['success','success','failed','stopped'])
            with patch('acquire_catalogue_media.ReviewDownloader.get',return_value=image) as fetch, \
                    patch('acquire_catalogue_media.check_space'), redirect_stdout(StringIO()):
                acquire(db,root,urls,{'paraofficinal.store'},2,True)
                self.assertEqual([call.args[0] for call in fetch.call_args_list],urls[3:])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM results WHERE file=?',
                                        (sha256(image).hexdigest()+'.png',)).fetchone()[0],4)

    def test_non_image_payload_stops_without_fetching_next_url(self):
        urls = ['https://paraofficinal.store/wp-content/uploads/a.webp',
                'https://paraofficinal.store/wp-content/uploads/b.webp']
        with TemporaryDirectory() as directory, sqlite3.connect(':memory:') as db:
            with patch('acquire_catalogue_media.ReviewDownloader.get',return_value=b'<html>error</html>') as fetch, \
                    patch('acquire_catalogue_media.check_space'), redirect_stdout(StringIO()):
                with self.assertRaisesRegex(AcquisitionStop,'Unexpected non-image'):
                    acquire(db,Path(directory),urls,{'paraofficinal.store'},2,True)
                self.assertEqual(fetch.call_count,1)
            self.assertEqual(db.execute('SELECT outcome FROM acquisition_metadata').fetchone()[0],'stopped')
