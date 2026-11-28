import csv
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catalogue import Search
from conversation import change_draft, turn
from visual_catalogue import (import_photo, indexed_colors, inspect_export, open_store,
                              photo_index, review_color, revoke_photo, visual_query)


class VisualTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Search.load()

    def test_color_request_and_selection_keep_quantity_and_identity(self):
        self.assertEqual(('CeraVe','cerave','green','khder',None),visual_query('CeraVe khder'))
        self.assertIsNone(visual_query('CeraVe sans vert'))
        self.assertEqual(('Bioderma','bioderma','pink','rose','cap'),
                         visual_query('Bioderma bouchon rose'))
        state = {'cart':{}}
        _, _, event = turn(self.index,state,'Bghit 5 CeraVe khder.')
        row, = state['intentions']
        self.assertEqual(5,row['quantity'])
        self.assertEqual(event['candidate_set'],row['candidate_set'])
        self.assertGreater(len(row['skus']),1)
        self.assertTrue(all('cerave' in self.index.names[sku].split() for sku in row['skus']))
        turn(self.index,state,'Le deuxième.')
        picked = row['skus'][1]
        self.assertEqual(picked,row['suggested'])
        self.assertEqual({},state['cart'])
        turn(self.index,state,'La dir ghi 3.')
        self.assertEqual(3,row['quantity'])
        turn(self.index,state,'W zid lia 7 lotion Cystiphane.')
        self.assertEqual([3,7],[r['quantity'] for r in state['intentions']])
        choice = dict(id=row['id'],sku=picked,candidate_set=row['candidate_set'])
        with self.assertRaises(ValueError):
            change_draft(state,{'action':'visual_choice','choices':[{**choice,'candidate_set':'stale'}]},self.index)
        with self.assertRaises(ValueError):
            change_draft(state,{'action':'visual_choice','choices':[{**choice,'sku':'630'}]},self.index)
        change_draft(state,{'action':'add','choices':[dict(id=row['id'],sku=picked,quantity=3)]},self.index)
        self.assertEqual({picked:3},state['cart'])

    def test_import_exact_sku_duplicate_and_missing_photo_mapping(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'export.csv'
            with source.open('w',newline='') as stream:
                writer = csv.writer(stream)
                writer.writerows([['SKU','Name','Images','Type','Parent'],
                                  ['0453','Name changed','https://never-fetched.invalid/example.jpg','variation','other'],
                                  ['0000453','Alternate','','simple',''],
                                  ['2102','Duplicate','','simple',''],
                                  ['2102','Duplicate','','simple','']])
            backing = root/'store.sqlite3'
            with closing(open_store(backing)) as db, db:
                report = inspect_export(source,self.index,db)
                self.assertEqual(1,report['exact_unique_sku_matches'])
                self.assertEqual(1,report['duplicate_sku_groups'])
                self.assertEqual(1,report['variant_image_rows'])
                self.assertEqual('0453',db.execute('SELECT sku FROM enrichment').fetchone()[0])
            self.assertEqual({},photo_index(self.index,backing,root/'objects'))

    def test_image_association_and_verified_attributes_are_separate(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest('Optional Pillow image import dependency not installed')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            media = root/'media'
            media.mkdir()
            image = Image.new('RGB',(70,80),'white')
            ImageDraw.Draw(image).rectangle((20,20,50,65),fill='green')
            image.save(media/'sample.png')
            (root/'outside.png').write_bytes((media/'sample.png').read_bytes())
            (media/'symlink.png').symlink_to(root/'outside.png')
            backing = root/'store.sqlite3'
            objects = root/'objects'
            with closing(open_store(backing)) as db, db:
                first = import_photo(db,self.index,media,'108393','sample.png','Synthetic test',objects)
                second = import_photo(db,self.index,media,'108403','sample.png','Synthetic test',objects)
                self.assertEqual(first,second)
                evidence,verification = db.execute('SELECT evidence,verification FROM analyses').fetchone()
                self.assertIn('green',evidence)
                self.assertNotIn('white',evidence)
                self.assertEqual('proposed',verification)
                review_color(db,'108393',first,'label','green','Synthetic chart','Synthetic test')
                with self.assertRaises(ValueError):
                    import_photo(db,self.index,media,'108393','symlink.png','Synthetic test',objects)
            images = photo_index(self.index,backing,objects)
            self.assertEqual({'108393':first,'108403':second}, images)
            self.assertEqual({'108393':{('label','green')}}, indexed_colors(images,backing))
            with closing(open_store(backing)) as db, db:
                revoke_photo(db,'108393',first,'Reviewer','Packaging changed')
            self.assertEqual({'108403':first},photo_index(self.index,backing,objects))

    def test_remote_acquisition_rejects_unapproved_or_nonpublic_sources(self):
        from unittest.mock import patch
        from acquire_catalogue_media import public_endpoint
        for url in ('http://catalogue.example/photo', 'https://foreign.example/photo',
                    'https://catalogue.example@foreign.example/photo',
                    'https://catalogue.example:8443/photo'):
            with self.assertRaises(ValueError):
                public_endpoint(url, {'catalogue.example'})
        with patch('acquire_catalogue_media.socket.getaddrinfo',
                   return_value=[(0,0,0,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError):
                public_endpoint('https://catalogue.example/photo',{'catalogue.example'})
        with patch('acquire_catalogue_media.socket.getaddrinfo',
                   return_value=[(0,0,0,'',('8.8.8.8',443))]):
            self.assertEqual(('catalogue.example','8.8.8.8','/photo?a=1'),
                             public_endpoint('https://catalogue.example/photo?a=1',{'catalogue.example'}))

    def test_format_confirmation_keeps_same_sku_and_the_full_expression(self):
        confirmed = self.index.interpret('3 Isdin Fusion Water Magic Glow, 50ml')
        line, = confirmed
        self.assertEqual((3,'116676'), (line['quantity'],line['items'][0]['sku']))
        self.assertIn('50ml',line['original'])
        mismatch = self.index.interpret('3 Isdin Fusion Water Magic Glow, 75ml')
        self.assertEqual(2,len(mismatch))
        self.assertEqual(3,mismatch[0]['quantity'])

    def test_visual_feedback_is_private_and_records_no_order_quantity(self):
        from catalogue import migrate, connect
        from visual_catalogue import observe_clarification
        state = {'cart':{}}
        turn(self.index,state,'Bghit 5 CeraVe khder.')
        turn(self.index,state,'Le deuxième.')
        row, = state['intentions']
        choice = {'id':row['id'],'sku':row['suggested'],'quantity':5}
        with TemporaryDirectory() as directory:
            path = Path(directory)/'test.sqlite3'
            migrate(path)
            with closing(connect(path)) as db, db:
                db.execute('INSERT INTO products(sku,name,visible) VALUES (?,?,1)',
                           (choice['sku'],self.index.products[choice['sku']]['name']))
                for _ in range(2):
                    observe_clarification(db,'synthetic-a',state,{'action':'add','choices':[choice]})
                self.assertEqual(1,db.execute("SELECT COUNT(*) FROM visual_feedback WHERE owner='synthetic-a'").fetchone()[0])
                self.assertEqual(0,db.execute("SELECT COUNT(*) FROM visual_feedback WHERE owner='synthetic-b'").fetchone()[0])
                columns = {item[1] for item in db.execute('PRAGMA table_info(visual_feedback)')}
                self.assertTrue({'quantity','original'}.isdisjoint(columns))
                self.assertEqual(0,db.execute('SELECT COUNT(*) FROM learning_rules').fetchone()[0])

    def test_visual_volume_and_brand_constraints_prevent_wrong_shortlist(self):
        for text, brand, volume in (
            ('Bghit jouj gel moussant CeraVe khder 473 ml','cerave','473ml'),
            ('عطيني ٣ ديال CeraVe أخضر 236 ml','cerave','236ml'),
            ('Je veux 4 Uriage vert 500 ml','uriage','500ml'),
        ):
            with self.subTest(text=text):
                state = {'cart':{}}
                turn(self.index,state,text)
                row, = state['intentions']
                self.assertTrue(row['review_required'])
                self.assertTrue(row['skus'])
                for sku in row['skus']:
                    self.assertTrue({brand,volume} <= set(self.index.names[sku].split()))
                self.assertEqual({}, state['cart'])

    def test_no_unreadable_or_changed_title_photo(self):
        try:
            from PIL import Image, UnidentifiedImageError
        except ImportError:
            self.skipTest('Optional Pillow image import dependency not installed')
        from catalogue import normalize
        with TemporaryDirectory() as directory:
            root = Path(directory)
            objects = root/'objects'
            backing = root/'visual.sqlite3'
            (root/'bad.jpg').write_text('not a picture')
            Image.new('RGB',(50,50),'white').save(root/'ok.jpg')
            with closing(open_store(backing)) as db, db:
                with self.assertRaises(UnidentifiedImageError):
                    import_photo(db,self.index,root,'108393','bad.jpg','Synthetic test',objects)
                import_photo(db,self.index,root,'108393','ok.jpg','Synthetic test',objects)
            new_title = 'Different title'
            changed = Search([{'sku':'108393','name':new_title,'normalized':normalize(new_title)}])
            self.assertEqual({},photo_index(changed,backing,objects))
