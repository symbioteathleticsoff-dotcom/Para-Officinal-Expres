#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
: "${EXPRESS_WHISPER_CLI:=whisper-cli}"
: "${EXPRESS_WHISPER_MODEL:=$PWD/data/models/ggml-large-v3-turbo-q5_0.bin}"
: "${EXPRESS_FFMPEG:=ffmpeg}"

command -v "$EXPRESS_FFMPEG" >/dev/null
if [ "${EXPRESS_TRANSCRIPTION_PROVIDER:-whisper}" = chirp3 ]; then
    : "${EXPRESS_GOOGLE_CLOUD_PROJECT:?Set the approved Google Cloud pilot project ID}"
    command -v gcloud >/dev/null
else
    command -v "$EXPRESS_WHISPER_CLI" >/dev/null
    if [ ! -s "$EXPRESS_WHISPER_MODEL" ]; then
        printf 'Offline Whisper model missing: %s\n' "$EXPRESS_WHISPER_MODEL" >&2
        exit 1
    fi
fi

export EXPRESS_WHISPER_CLI EXPRESS_WHISPER_MODEL EXPRESS_FFMPEG
export EXPRESS_INTERPRETATION_MODE=deterministic EXPRESS_TEST_VOICE_ORDERING=1
exec python3 -Bu server.py --port "${1:-8024}"
