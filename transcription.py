"""Optional, single-flight, offline transcription with whisper.cpp."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock


class LocalTranscriber:
    MAX_BYTES = 5_000_000
    FORMATS = {'audio/webm': 'matroska', 'audio/ogg': 'ogg', 'audio/mp4': 'mov'}

    def __init__(self, executable='', model='', ffmpeg='ffmpeg'):
        self.executable = executable
        self.model = model
        self.ffmpeg = ffmpeg
        self.lock = Lock()

    @property
    def ready(self):
        return bool(self.executable and self.model and Path(self.model).is_file())

    def transcribe(self, audio, mime):
        if not self.ready:
            raise RuntimeError('Transcription locale non configurée.')
        if not self.lock.acquire(blocking=False):
            raise RuntimeError('Une transcription est en cours. Réessayez dans un instant.')
        try:
            with TemporaryDirectory(prefix='express-vocal-') as directory:
                wav = Path(directory) / 'input.wav'
                transcript = Path(directory) / 'transcript'
                subprocess.run(
                    [self.ffmpeg, '-nostdin', '-v', 'error', '-protocol_whitelist', 'pipe,file',
                     '-f', self.FORMATS[mime], '-i', 'pipe:0', '-t', '300',
                     '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', str(wav)],
                    input=audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    check=True, timeout=25
                )
                subprocess.run(
                    [self.executable, '-m', self.model, '-f', str(wav), '-l', 'auto',
                     '-otxt', '-of', str(transcript), '-np'],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    check=True, timeout=150
                )
                text = transcript.with_suffix('.txt').read_text(encoding='utf-8').strip()
                if not text:
                    raise RuntimeError('Aucune parole reconnue.')
                return text
        except (subprocess.SubprocessError, OSError) as error:
            raise RuntimeError('Transcription indisponible. Réessayez avec un autre enregistrement.') from error
        finally:
            self.lock.release()
