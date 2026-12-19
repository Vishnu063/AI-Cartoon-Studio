#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install 'piper-tts==1.4.2'
mkdir -p voices
.venv/bin/python -m piper_tts.download_voices --download-dir voices en_US-lessac-low
