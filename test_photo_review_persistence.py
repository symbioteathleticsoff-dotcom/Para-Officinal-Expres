"""Persist reviewer decisions only in a temporary fixture store."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from catalogue import Search, normalize
import photo_review
import visual_catalogue


class PhotoReviewPersistenceTests(unittest.TestCase):
    def test_review_decisions_and_revocation_persist_across_connections(self):
        index = Search([{'sku':'0042','name':'EXEMPLE BAUME 50 ML',
                        'normalized':normalize('EXEMPLE BAUME 50 ML')}])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            store = root/'review.sqlite3'
            media = root/'quarantine'
            thumbs = root/'thumbnails'
            media.mkdir()
            image = Image.new('RGB',(120,100),'white')
            ImageDraw.Draw(image).rectangle((25,15,90,85),fill='blue')
            fixture = media/'fixture.png'
            image.save(fixture)
            digest = sha256(fixture.read_bytes()).hexdigest()
            fixture.rename(media/(digest+'.png'))
            record = {'sku':'0042','name':'EXEMPLE BAUME 50 ML','hash':digest,
                      'file':digest+'.png','related':[],'reason':'Photo à vérifier'}
            def open_fixture():
                return visual_catalogue.open_store(store)
            def import_fixture(db, search, path, sku, filename, reviewer):
                return visual_catalogue.import_photo(db,search,path,sku,filename,reviewer,objects=thumbs)
            with patch.object(photo_review,'MEDIA',media), \
                 patch.object(photo_review,'open_store',open_fixture), \
                 patch.object(photo_review,'import_photo',import_fixture):
                with closing(open_fixture()) as db, db:
                    db.executescript(photo_review.TABLES)
                    db.execute('INSERT INTO phase12_image_queue VALUES (?,?,?)',
                               ('0042',digest,json.dumps(record)))
                self.assertEqual('0042',photo_review.read_queue(status='pending')[0]['sku'])
                body = {'sku':'0042','hash':digest,'reason':'Synthetic review evidence'}
                photo_review.decide(index,{**body,'decision':'approve'},'fixture reviewer')
                self.assertEqual('approve',photo_review.read_queue(status='approve')[0]['decision'])
                self.assertIn('0042',visual_catalogue.photo_index(index,store,thumbs))
                photo_review.decide(index,{**body,'decision':'reject'},'fixture reviewer')
                self.assertEqual('reject',photo_review.read_queue(status='reject')[0]['decision'])
                self.assertEqual({},visual_catalogue.photo_index(index,store,thumbs))
                with closing(open_fixture()) as db:
                    events = db.execute('SELECT sku,decision,reviewer FROM phase12_image_decisions ORDER BY rowid').fetchall()
                self.assertEqual([('0042','approve','fixture reviewer'),('0042','reject','fixture reviewer')],events)
