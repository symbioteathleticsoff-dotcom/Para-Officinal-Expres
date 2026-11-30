"""Optional, single-flight, offline transcription with whisper.cpp."""
from pathlib import Path
import re
import subprocess
import unicodedata
from tempfile import TemporaryDirectory
from threading import Lock


DARIJA_LATIN = {
    'سلام': 'salam', 'عافاك': '3afak', 'بغيت': 'bghit', 'بغية': 'bghit',
    'عطيني': '3tini', 'ديال': 'dyal', 'ديل': 'dyal', 'صابون': 'savon',
    'الصابون': 'savon', 'نوفوباك': 'Novobac', 'سيستيفان': 'Cystiphane',
    'لوسيون': 'lotion', 'سيرافي': 'CeraVe', 'اورياج': 'Uriage', 'يورياج': 'Uriage',
    'واحد': 'wahed', 'واحدة': 'wa7da', 'جوج': 'jouj', 'زوج': 'jouj',
    'تلاتة': 'tlata', 'ثلاثة': 'tlata', 'اربعة': 'rb3a', 'خمسة': 'khamsa',
    'خمسا': 'khamsa', 'خمسه': 'khamsa', 'ستة': 'setta', 'سبعة': 'sb3a', 'ثمانية': 'tmnya',
    'تسعة': 'ts3a', 'عشرة': '3chra', 'و': 'w',
}
ARABIC_LETTERS = dict(zip(
    'ابتثجحخدذرزسشصضطظعغفقكلمنهويىةءڤ',
    ('a','b','t','th','j','7','kh','d','dh','r','z','s','ch','s','d','t',
     'dh','3','gh','f','q','k','l','m','n','h','ou','i','a','a','2','v'),
))


def latin_darija(text):
    text = ''.join(char for char in unicodedata.normalize('NFKD', text)
                   if not unicodedata.combining(char))
    text = re.sub(r'\b(?:نوفو|نوو)\s+با?ك\b', 'نوفوباك', text)
    text = re.sub(r'^بريس(?=\s+(?:خمسا|خمسة)\s+ديال\b)', 'بغيت', text)

    def convert(match):
        word = match[0]
        return DARIJA_LATIN.get(word, ''.join(ARABIC_LETTERS.get(char, char) for char in word))

    text = re.sub(r'[\u0621-\u064aڤ]+', convert, text)
    text = text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹،؟', '01234567890123456789,?'))
    # Correct observed voice spellings only when the product type is present.
    return re.sub(
        r'\b(?:brit|bghit)\s+(?P<count>khamsa|khmsa|5)\s+'
        r'(?:dial|dyal)\s*(?:saoun|saououn|savon)\s+(?:nou\s+bak|novobac)\b',
        r'bghit \g<count> dyal savon Novobac', text, flags=re.IGNORECASE,
    )


def normalize_voice_transcript(text, language):
    if language == 'ar':
        text = latin_darija(text)
    else:
        text = re.sub(r'\bsavons?\s+(?:au\s+)?nouveau[ -]bac\b', 'savon Novobac',
                      text, flags=re.IGNORECASE)
    if language == 'ar':
        intent = r'(?:bghit|brit[e]?)'
        text = re.sub(rf'(?<=\S)[ \t]+(?:ou|w|o|et)[ \t]+(?={intent}\b)', '\n', text,
                      flags=re.IGNORECASE)
    text = re.sub(
        r'\bbrite\s+([ée]cran\s+(?:de\s+)?la\s+roche[- ]posay\s+uv\s*mine)\s+1(?=[.!?]*\s*(?:[,;\n]|$))',
        r'bghit 1 \1', text, flags=re.IGNORECASE,
    )
    if language == 'ar':
        text = re.sub(r'^([ \t]*)brite?\b', r'\1bghit', text,
                      flags=re.IGNORECASE | re.MULTILINE)
    return re.sub(r'(\bla\s+roche[- ]posay\s+)uv\s*mine\b',
                  r'\1UVMune', text, flags=re.IGNORECASE)


class LocalTranscriber:
    MAX_BYTES = 5_000_000
    LANGUAGES = frozenset({'ar', 'fr'})
    FORMATS = {'audio/webm': 'matroska', 'audio/ogg': 'ogg', 'audio/mp4': 'mov'}

    def __init__(self, executable='', model='', ffmpeg='ffmpeg'):
        self.executable = executable
        self.model = model
        self.ffmpeg = ffmpeg
        self.lock = Lock()

    @property
    def ready(self):
        return bool(self.executable and self.model and Path(self.model).is_file())

    def transcribe(self, audio, mime, language='ar'):
        if language not in self.LANGUAGES:
            raise ValueError('Langue de transcription non prise en charge.')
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
                    [self.executable, '-m', self.model, '-f', str(wav), '-l', language,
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
