"""Explicitly authorized, read-only acquisition into a local review quarantine."""
import argparse
import fcntl
from contextlib import closing
from hashlib import sha256
from http.client import HTTPSConnection
from io import BytesIO
from ipaddress import ip_address
import json
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import ssl
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from urllib.parse import quote, unquote, urljoin, urlsplit
from xml.etree import ElementTree

from PIL.Image import DecompressionBombError

from visual_catalogue import MAX_BYTES
from catalogue_image_formats import is_avif, open_raster

RESERVE = 3 * 1024**3
IMAGE_SUFFIX = re.compile(r'\.(?:webp|png|jpe?g|avif|bmp|svg)$',re.I)


def image_path(target):
    decoded = unquote(target)
    return (decoded.startswith('/wp-content/uploads/') and bool(IMAGE_SUFFIX.search(decoded))
            and not {'..','.'}.intersection(decoded.split('/')) and '\\' not in decoded
            and not any(ord(ch)<32 for ch in decoded))


def check_space(path, additional=MAX_BYTES):
    if shutil.disk_usage(path).free < RESERVE + additional:
        raise AcquisitionStop('Stopped to preserve the 3 GiB free-space reserve')


def is_raster_payload(raw):
    return (raw.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff', b'BM'))
            or (raw.startswith(b'RIFF') and raw[8:12] == b'WEBP')
            or is_avif(raw))



def public_endpoint(url, domains):
    parts = urlsplit(url)
    host = parts.hostname
    if (parts.scheme != 'https' or host not in domains or parts.username or parts.password
            or parts.port not in (None, 443) or parts.fragment or any(ord(ch)<33 for ch in url)):
        raise ValueError('URL is outside the approved HTTPS origins')
    resolved = socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    addresses = list(dict.fromkeys(info[4][0] for info in resolved))
    if not addresses or any(not ip_address(address).is_global for address in addresses):
        raise ValueError('DNS returned an address outside public internet space')
    path = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
    query = quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
    return host, addresses[0], path + ('?'+query if query else '')


class PinnedHTTPS(HTTPSConnection):
    def __init__(self, host, ip):
        super().__init__(host,timeout=8,context=ssl.create_default_context())
        self.ip = ip

    def connect(self):
        # Preserve hostname validation and SNI while pinning the validated address.
        raw_socket = socket.create_connection((self.ip,443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw_socket,server_hostname=self.host)
        except Exception:
            raw_socket.close()
            raise


class AcquisitionStop(RuntimeError):
    pass


class HTTPStatus(OSError):
    def __init__(self, status):
        self.status = status
        super().__init__(f'HTTP {status}')


class ReviewDownloader:
    def __init__(self, domains, minimum_interval=1.0, uploads_only=False):
        self.domains = domains
        self.interval = minimum_interval
        self.uploads_only = uploads_only
        self.last_request = 0

    def get(self, url):
        start = monotonic()
        for _ in range(4):
            delay = self.interval-(monotonic()-self.last_request)
            if delay>0:
                sleep(delay)
            try:
                host, ip, target = public_endpoint(url,self.domains)
            except ValueError as error:
                raise AcquisitionStop(str(error)) from error
            if self.uploads_only and not image_path(urlsplit(url).path):
                raise AcquisitionStop('Redirect is outside the approved upload image paths')
            self.last_request = monotonic()
            with closing(PinnedHTTPS(host,ip)) as session:
                session.request('GET',target,headers={'Accept':'image/jpeg,image/png,image/webp,image/avif,image/bmp,image/svg+xml'})
                with closing(session.getresponse()) as response:
                    if response.status in {301,302,303,307,308} and response.getheader('Location'):
                        url = urljoin(url,response.getheader('Location'))
                        continue
                    if response.status != 200:
                        raise HTTPStatus(response.status)
                    size = response.getheader('Content-Length')
                    if size is not None and (not size.isdigit() or int(size)>MAX_BYTES):
                        raise ValueError('Excessive or invalid Content-Length')
                    buffer = BytesIO()
                    while monotonic()-start<35:
                        chunk = response.read1(65536)
                        if not chunk:
                            return buffer.getvalue()
                        buffer.write(chunk)
                        if buffer.tell()>MAX_BYTES:
                            raise ValueError('Image exceeds the size limit')
                    raise TimeoutError('Image exceeded the transfer deadline')
        raise ValueError('Too many redirects')


def validated_file(raw):
    image, extension = open_raster(raw)
    with image:
        return extension, *image.size


def validated_vector(raw):
    text = raw.decode('utf-8-sig')
    if re.search(r'<!\s*(?:doctype|entity)', text, re.I):
        raise ValueError('SVG document type declarations are forbidden')
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise ValueError('Invalid SVG') from error
    if root.tag != '{http://www.w3.org/2000/svg}svg':
        raise ValueError('Invalid SVG root')
    view = root.get('viewBox','').split()
    def dimension(name, position):
        match = re.fullmatch(r'(\d+(?:\.\d+)?)(?:px)?', root.get(name,''))
        return round(float(match[1] if match else view[position]))
    try:
        width,height = dimension('width',2),dimension('height',3)
    except (IndexError, ValueError, OverflowError) as error:
        raise ValueError('SVG dimensions unavailable') from error
    if not 1 <= width <= 8000 or not 1 <= height <= 8000:
        raise ValueError('Invalid SVG dimensions')
    return 'svg',width,height


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest',type=Path,help='JSON file containing a list of reviewed source URLs')
    parser.add_argument('--output',type=Path,required=True,help='Local quarantine directory')
    parser.add_argument('--allow-domain',action='append',required=True)
    parser.add_argument('--approved-download',action='store_true',
                        help='Set only after explicit approval for these hosts and URLs')
    parser.add_argument('--max-files',type=int,default=20)
    parser.add_argument('--retry-local-format-errors', '--retry-avif-decode',
                        dest='retry_local_formats',action='store_true',
                        help='Retry downloads rejected by the previous local AVIF or URL encoding implementation')
    parser.add_argument('--all-batches',action='store_true',help='Process the full manifest in capped batches')
    args = parser.parse_args()
    if not args.approved_download or not 1<=args.max_files<=500:
        parser.error('Explicit download approval and a cap from 1 to 500 files are required')
    urls = json.loads(args.manifest.read_text())
    if not isinstance(urls,list) or any(not isinstance(url,str) or len(url)>2048 for url in urls):
        parser.error('Expected a JSON list of URL strings of at most 2048 characters')
    if any(urlsplit(url).hostname not in args.allow_domain or urlsplit(url).scheme!='https'
           or not image_path(urlsplit(url).path) for url in urls):
        parser.error('Manifest contains a URL outside the approved image scope')
    args.output.mkdir(parents=True,exist_ok=True)
    try:
        with (args.output/'acquisition.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with closing(sqlite3.connect(args.output/'progress.sqlite3',timeout=10)) as db:
                acquire(db,args.output,list(dict.fromkeys(urls)),set(args.allow_domain),
                        args.max_files,args.all_batches,args.retry_local_formats)
    except BlockingIOError:
        raise SystemExit('Another acquisition holds the quarantine lock.')
    except AcquisitionStop as error:
        raise SystemExit('Acquisition stopped safely: '+str(error))
    except KeyboardInterrupt:
        raise SystemExit('Acquisition interrupted. Committed progress is retained.')


def acquire(db, output, urls, domains, batch_size, all_batches, retry_local_formats=False):
    check_space(output)
    downloader = ReviewDownloader(domains,uploads_only=True)
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS results(
            url_hash TEXT PRIMARY KEY, file TEXT, width INTEGER, height INTEGER, error TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS acquisition_metadata(
            url_hash TEXT PRIMARY KEY, original_url TEXT NOT NULL, bytes INTEGER, content_hash TEXT,
            outcome TEXT NOT NULL, checked_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    completed = 0
    consecutive_server_errors = 0
    for url in urls:
        key = sha256(url.encode()).hexdigest()
        old = db.execute('SELECT file,error FROM results WHERE url_hash=?',(key,)).fetchone()
        if old and old[0] and (output/old[0]).is_file():
            continue
        if all_batches and db.execute("SELECT 1 FROM acquisition_metadata WHERE url_hash=? AND outcome='failed'",
                                      (key,)).fetchone():
            message = old[1] if old and old[1] else ''
            old_avif = urlsplit(url).path.lower().endswith('.avif') and (
                'cannot identify image file' in message or message == 'AVIF decoder could not verify the image')
            old_encoding = message.startswith("'ascii' codec can't encode character")
            if not (retry_local_formats and (old_avif or old_encoding)):
                continue
        if not all_batches and completed >= batch_size:
            break
        check_space(output)
        if completed % batch_size == 0:
            print(json.dumps({'batch':completed//batch_size+1,'free_bytes':shutil.disk_usage(output).free}),
                  flush=True)
        completed += 1
        failure = None
        stop = False
        name = size = content = width = height = None
        try:
            for attempt in range(2):
                try:
                    raw = downloader.get(url)
                    break
                except HTTPStatus as error:
                    if error.status in {401,403,407,429,451}:
                        raise AcquisitionStop(str(error)) from error
                    if error.status < 500:
                        raise
                    consecutive_server_errors += 1
                    if attempt or consecutive_server_errors >= 2:
                        raise AcquisitionStop('Repeated '+str(error)) from error
                    sleep(3)
                except OSError as error:
                    if attempt:
                        raise AcquisitionStop('Repeated transport failure: '+type(error).__name__) from error
                    sleep(3)
            consecutive_server_errors = 0
            prefix = raw[:4096].lstrip().lower()
            if prefix.startswith((b'<!doctype html',b'<html')) and any(
                marker in prefix for marker in (b'access denied', b'captcha', b'just a moment', b'too many requests')
            ):
                raise AcquisitionStop('Unexpected HTML access check from the image origin')
            if urlsplit(url).path.lower().endswith('.svg'):
                try:
                    extension,width,height = validated_vector(raw)
                except (ValueError, UnicodeError) as error:
                    raise AcquisitionStop('Invalid SVG content from the image origin') from error
            else:
                if not is_raster_payload(raw):
                    raise AcquisitionStop('Unexpected non-image content from the image origin')
                extension,width,height = validated_file(raw)
            size = len(raw)
            content = sha256(raw).hexdigest()
            name = content+'.'+extension
            target = output/name
            if not target.exists():
                check_space(output,size + 65536)
                temporary = None
                try:
                    with NamedTemporaryFile(dir=output,delete=False) as stream:
                        temporary = Path(stream.name)
                        stream.write(raw)
                    temporary.replace(target)
                except OSError as error:
                    raise AcquisitionStop('Local image write failed: '+str(error)) from error
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)
        except AcquisitionStop as error:
            failure,stop = str(error),True
        except HTTPStatus as error:
            failure = str(error)
            consecutive_server_errors = 0
        except (ValueError,OSError,DecompressionBombError) as error:
            failure = str(error) or type(error).__name__
        if failure:
            name = None
        with db:
            db.execute('INSERT OR REPLACE INTO results VALUES (?,?,?,?,?)',(key,name,width,height,failure))
            db.execute('INSERT OR REPLACE INTO acquisition_metadata(url_hash,original_url,bytes,content_hash,outcome) '
                       'VALUES (?,?,?,?,?)',(key,url,size,content,'stopped' if stop else 'failed' if failure else 'success'))
        print(json.dumps({'processed':completed,'url_hash':key,'file':name,'bytes':size,
                          'error':failure,'stopped':stop}),flush=True)
        if stop:
            raise AcquisitionStop(failure)


if __name__=='__main__':
    main()
