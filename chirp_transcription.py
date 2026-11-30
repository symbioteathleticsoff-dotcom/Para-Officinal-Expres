"""Opt-in Google Chirp 3 recognition for the loopback pilot."""
from base64 import b64encode
import json
import re
from shutil import which
import subprocess
from threading import Lock
from time import monotonic
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from transcription import LocalTranscriber


class ChirpTranscriber:
    MAX_BYTES = LocalTranscriber.MAX_BYTES
    MAX_SECONDS = 60
    FORMATS = LocalTranscriber.FORMATS
    LANGUAGES = {'ar': 'ar-MA', 'fr': 'fr-FR'}
    PHRASES = ('savon Novobac', 'Cystiphane lotion', 'Uriage huile lavante', 'Acniben mousse')

    def __init__(self, project, ffmpeg='ffmpeg'):
        self.project = project
        self.ffmpeg = ffmpeg
        self.lock = Lock()
        self.token = ''
        self.token_cached_until = 0

    @property
    def ready(self):
        return bool(re.fullmatch('[a-z][a-z0-9-]{4,28}[a-z0-9]', self.project)
                    and which('gcloud') and which(self.ffmpeg))

    def transcribe(self, audio, mime, language='ar'):
        if not self.ready:
            raise RuntimeError('Configurez le projet Google Cloud et les outils du pilote Chirp 3.')
        if not self.lock.acquire(blocking=False):
            raise RuntimeError('Une transcription est en cours. Réessayez dans un instant.')
        try:
            pcm = subprocess.run(
                [self.ffmpeg, '-nostdin', '-v', 'error', '-protocol_whitelist', 'pipe,file',
                 '-f', self.FORMATS[mime], '-i', 'pipe:0', '-t', str(self.MAX_SECONDS + 1),
                 '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', 'pipe:1'],
                input=audio, capture_output=True, check=True, timeout=5,
            ).stdout
            if not pcm or len(pcm) > self.MAX_SECONDS * 16000 * 2:
                raise RuntimeError('Enregistrez un message vocal de 60 secondes maximum.')
            if monotonic() >= self.token_cached_until:
                self.token = subprocess.run(
                    ['gcloud', 'auth', 'application-default', 'print-access-token'],
                    capture_output=True, text=True, check=True, timeout=8,
                ).stdout.strip()
                if not self.token:
                    raise RuntimeError('Identifiants Google indisponibles. Réessayez.')
                self.token_cached_until = monotonic() + 300
            return self.recognize(pcm, language, self.token, {
                'explicitDecodingConfig': {
                    'encoding': 'LINEAR16', 'sampleRateHertz': 16000, 'audioChannelCount': 1,
                },
            })
        except HTTPError as error:
            if error.code == 401:
                self.token_cached_until = 0
            raise RuntimeError(f'Chirp 3 indisponible (HTTP {error.code}). Vérifiez le projet Google Cloud.') from error
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            raise RuntimeError('La transcription prend trop de temps. Réessayez.') from error
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            raise RuntimeError('Chirp 3 indisponible. Vérifiez les identifiants Google et réessayez.') from error
        finally:
            self.lock.release()


    def recognize(self, audio, language, token, decoding):
        body = {
            'config': {
                **decoding,
                'languageCodes': [self.LANGUAGES[language]],
                'model': 'chirp_3',
                'adaptation': {'phraseSets': [{'inlinePhraseSet': {
                    'phrases': [{'value': phrase} for phrase in self.PHRASES],
                }}]},
            },
            'content': b64encode(audio).decode('ascii'),
        }
        request = Request(
            f'https://eu-speech.googleapis.com/v2/projects/{self.project}/locations/eu/recognizers/_:recognize',
            json.dumps(body).encode(),
            {'Authorization': f'Bearer {token}', 'X-Goog-User-Project': self.project,
             'Content-Type': 'application/json'},
        )
        with urlopen(request, timeout=15) as response:
            result = json.load(response)
        text = ' '.join(segment['alternatives'][0]['transcript'].strip()
                        for segment in result.get('results', []) if segment.get('alternatives'))
        if not text:
            raise RuntimeError('Aucune parole reconnue.')
        return text


class HostedChirpTranscriber(ChirpTranscriber):
    MAX_BYTES = 1_000_000

    def __init__(self, project, credentials):
        super().__init__(project)
        self.credentials = credentials

    @property
    def ready(self):
        return bool(re.fullmatch('[a-z][a-z0-9-]{4,28}[a-z0-9]', self.project) and self.credentials)

    def transcribe(self, audio, mime, language='ar'):
        from google.auth.exceptions import GoogleAuthError
        from google.auth.transport.requests import Request as AuthRequest

        if not self.lock.acquire(blocking=False):
            raise RuntimeError('Une transcription est en cours. Réessayez dans un instant.')
        try:
            if not self.credentials.valid:
                request = AuthRequest()
                self.credentials.refresh(lambda *args, **kwargs: request(*args, **{**kwargs, 'timeout': 8}))
            return self.recognize(audio, language, self.credentials.token, {'autoDecodingConfig': {}})
        except HTTPError as error:
            if error.code == 401:
                self.credentials.token = None
            raise RuntimeError('La transcription est momentanément indisponible. Réessayez.') from error
        except TimeoutError as error:
            raise RuntimeError('La transcription prend trop de temps. Réessayez.') from error
        except (OSError, ValueError, GoogleAuthError) as error:
            raise RuntimeError('La transcription est momentanément indisponible. Réessayez.') from error
        finally:
            self.lock.release()
