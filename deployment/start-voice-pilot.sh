#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
: "${EXPRESS_WHISPER_CLI:=whisper-cli}"
: "${EXPRESS_WHISPER_MODEL:=$PWD/data/models/ggml-large-v3-turbo-q5_0.bin}"
: "${EXPRESS_FFMPEG:=ffmpeg}"

command -v "$EXPRESS_WHISPER_CLI" >/dev/null
command -v "$EXPRESS_FFMPEG" >/dev/null
if [ ! -s "$EXPRESS_WHISPER_MODEL" ]; then
    printf 'Offline Whisper model missing: %s\n' "$EXPRESS_WHISPER_MODEL" >&2
    exit 1
fi

export EXPRESS_WHISPER_CLI EXPRESS_WHISPER_MODEL EXPRESS_FFMPEG
export EXPRESS_INTERPRETATION_MODE=deterministic EXPRESS_TEST_VOICE_ORDERING=1
exec python3 -Bu server.py --port "${1:-8024}"
