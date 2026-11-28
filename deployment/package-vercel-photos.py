"""Export verified catalogue display thumbnails for a Vercel simulator deployment."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from PIL import Image

from catalogue import EXCLUDED, read_source
from visual_catalogue import OBJECTS, photo_index, title_hash


def main(source, staging):
    _, rows = read_source(source)
    products = {sku: {'name': name} for _, sku, name in rows if sku not in EXCLUDED}
    photos = photo_index(SimpleNamespace(products=products))
    if not photos:
        raise ValueError('No verified catalogue photographs found')
    output = staging / 'catalogue-photo'
    output.mkdir()
    converted = {}
    manifest = {}
    for sku, original in photos.items():
        if original not in converted:
            with Image.open(OBJECTS / (original + '.jpg')) as image:
                image.thumbnail((224, 224), Image.Resampling.LANCZOS)
                thumbnail = BytesIO()
                image.convert('RGB').save(thumbnail, 'JPEG', quality=76, optimize=True)
            content = thumbnail.getvalue()
            digest = sha256(content).hexdigest()
            (output / (digest + '.jpg')).write_bytes(content)
            converted[original] = digest
        manifest[sku] = [title_hash(products[sku]['name']), converted[original]]
    (staging / 'preview-photos.json').write_text(json.dumps(manifest), encoding='utf-8')
    print(f'Packaged photos for {len(manifest):,} catalogue SKUs.')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
