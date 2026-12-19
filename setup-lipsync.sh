#!/bin/bash
# Optional speech alignment for English dialogue. Preserve existing installations.
set -euo pipefail
cd "$(dirname "$0")"
if [ -x tools/rhubarb/rhubarb ]; then
  tools/rhubarb/rhubarb --version
  exit
fi
if command -v rhubarb >/dev/null; then
  rhubarb --version
  exit
fi
case "$(uname -s)-$(uname -m)" in
  Darwin-x86_64|Darwin-arm64)
    platform=macOS
    checksum=2d25c0ad89c0435d864a0f9ddb9d44757def8bf354b86be28eb3b5e7e9d78f62
    ;;
  Linux-x86_64)
    platform=Linux
    checksum=bd260905e88d0bdadbd4d7b452cae3b78a880fe27d10d51586772f84aac69f71
    ;;
  *) echo "Install Rhubarb for your platform on PATH. The audio estimate also works without it."; exit 1 ;;
esac
mkdir -p tools
if [ -e tools/rhubarb ]; then
  echo 'Existing tools/rhubarb directory has no executable. Check that folder before installing.'
  exit 1
fi
tmp="$(mktemp -d tools/.sync.XXXXXX)"
trap 'rm -rf "$tmp"' EXIT
name="Rhubarb-Lip-Sync-1.13.0-$platform"
curl -fL --retry 2 "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.13.0/$name.zip" -o "$tmp/sync.zip"
python3 - "$tmp/sync.zip" "$checksum" <<'PY'
import hashlib,sys
with open(sys.argv[1],"rb") as f:
    digest=hashlib.sha256(f.read()).hexdigest()
if digest!=sys.argv[2]:
    raise SystemExit("Rhubarb archive checksum mismatch")
PY
unzip -q "$tmp/sync.zip" -d "$tmp"
chmod +x "$tmp/$name/rhubarb"
"$tmp/$name/rhubarb" --version
mv "$tmp/$name" tools/rhubarb
echo 'Restart with FAST_SYNC=0 bash start.command for dialogue-assisted English lip sync.'
