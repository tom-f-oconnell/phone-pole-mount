#!/usr/bin/env bash
# Create venv next to this script and install the pinned CAD toolchain.
# Needs only Python 3.12+, git and network access (PyPI and GitHub); nothing is
# installed system-wide.  Re-running is safe.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys; raise SystemExit(not ((3, 12) <= sys.version_info[:2] <= (3, 14)))'; then
    echo "error: need Python 3.12 to 3.14 (found: $("$PYTHON" --version 2>&1))." >&2
    echo "       Point PYTHON at a suitable interpreter, e.g. PYTHON=python3.12 ./setup.sh" >&2
    exit 1
fi

if [ ! -x venv/bin/python ]; then
    "$PYTHON" -m venv venv
fi
venv/bin/python -m pip install --quiet --upgrade pip
venv/bin/python -m pip install --quiet -r requirements.txt
venv/bin/python -c 'import build123d, bd_warehouse; print("ready: build123d", build123d.__version__)'
