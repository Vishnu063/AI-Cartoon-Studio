#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then source .venv/bin/activate; fi
if [ -x tools/rhubarb/rhubarb ]; then export PATH="$PWD/tools/rhubarb:$PATH"; fi
export FAST_SYNC="${FAST_SYNC:-1}"
exec python3 studio.py
