#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || { echo "Install FFmpeg first (brew install ffmpeg on Mac)"; exit 1; }
[ -x .venv/bin/python ] || "${PYTHON:-python3}" -m venv .venv
.venv/bin/python -m pip install numpy scipy soundfile 'kokoro-onnx==0.6.1'
mkdir -p voices
verify() {
 .venv/bin/python -c 'import hashlib,sys
with open(sys.argv[1],"rb") as f:
 h=hashlib.sha256()
 for block in iter(lambda:f.read(1048576),b""): h.update(block)
 sys.exit(h.hexdigest()!=sys.argv[2])' "$1" "$2"
}
fetch() {
 local file="voices/$1"
 if [ -f "$file" ] && verify "$file" "$2"; then return; fi
 curl -fL --retry 2 "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/$1" -o "$file.part"
 verify "$file.part" "$2" || { echo "Checksum failed for $1"; exit 1; }
 mv "$file.part" "$file"
}
fetch kokoro-v1.0.onnx 7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5
fetch voices-v1.0.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
echo "Run bash start.command"
