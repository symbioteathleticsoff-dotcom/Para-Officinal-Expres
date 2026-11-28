"""Decode local raster sources while preserving their original bytes."""
from io import BytesIO
import subprocess
import tempfile
from pathlib import Path
from shutil import disk_usage

from PIL import Image
try:
    from PIL.AvifImagePlugin import SUPPORTED as NATIVE_AVIF
except ImportError:
    NATIVE_AVIF = False

PHOTO_FORMATS = {'PNG':'png','JPEG':'jpg','WEBP':'webp','AVIF':'avif','BMP':'bmp'}


def is_avif(raw):
    if len(raw) < 16 or raw[4:8] != b'ftyp':
        return False
    end = int.from_bytes(raw[:4], 'big')
    return 16 <= end <= min(len(raw), 1024) and any(
        raw[i:i+4] in (b'avif',b'avis') for i in range(8,end,4) if i!=12
    )


def check_dimensions(width, height):
    if min(width,height)<32 or max(width,height)>8000 or width*height>26_000_000:
        raise ValueError('Invalid image dimensions')


def open_raster(raw):
    """Return a decoded image and its original container extension."""
    if is_avif(raw) and not NATIVE_AVIF:
        try:
            arguments = ['ffmpeg','-v','error','-xerror','-nostdin','-protocol_whitelist','pipe',
                         '-max_pixels','26000000','-f','mov','-i','pipe:0','-map','0:v:0','-frames:v','1',
                         '-f','image2pipe','-c:v','png','pipe:1']
            result = subprocess.run(arguments,input=raw,stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,timeout=15)
            if result.returncode or not result.stdout:
                # Some AVIF layouts require seekable input. Restrict access to the
                # temporary source descriptor and the output pipe.
                directory = Path(tempfile.gettempdir())
                if disk_usage(directory).free < 3*1024**3 + len(raw) + 65536:
                    from acquire_catalogue_media import AcquisitionStop
                    raise AcquisitionStop('Stopped to preserve the 3 GiB free-space reserve during AVIF decode')
                arguments[arguments.index('pipe')] = 'fd,pipe'
                position = arguments.index('-i')
                arguments[position:position+2] = ['-fd','0','-i','fd:']
                with tempfile.TemporaryFile(dir=directory) as source:
                    source.write(raw)
                    source.seek(0)
                    result = subprocess.run(arguments,stdin=source,stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE,timeout=15)
            if result.returncode or not result.stdout:
                diagnostics = result.stderr.lower()
                if b'picture size' in diagnostics or b'max_pixels' in diagnostics:
                    reason = 'pixel limit or invalid dimensions'
                elif b'unsupported' in diagnostics or b'not implemented' in diagnostics:
                    reason = 'unsupported container or codec feature'
                elif b'moov atom not found' in diagnostics or b'partial file' in diagnostics:
                    reason = 'container metadata missing or incomplete'
                elif b'invalid' in diagnostics or b'error parsing' in diagnostics:
                    reason = 'invalid container or coded image'
                else:
                    reason = 'no decodable frame'
                raise ValueError('AVIF decoder could not verify the image: '+reason)
            preview = result.stdout
        except subprocess.TimeoutExpired as error:
            raise ValueError('AVIF decoder exceeded the local time limit') from error
        except OSError as error:
            raise ValueError('AVIF decoder unavailable') from error
        image = Image.open(BytesIO(preview),formats=('PNG',))
        extension = 'avif'
    else:
        with Image.open(BytesIO(raw), formats=tuple(PHOTO_FORMATS)) as source:
            check_dimensions(*source.size)
            extension = PHOTO_FORMATS[source.format]
            source.verify()
        image = Image.open(BytesIO(raw),formats=tuple(PHOTO_FORMATS))
    try:
        check_dimensions(*image.size)
        image.load()
    except Exception:
        image.close()
        raise
    return image, extension
