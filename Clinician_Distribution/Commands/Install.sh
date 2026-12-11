#!/bin/bash
# One-time setup: installs the toolbox's Python packages in its own folder
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 1
for PYTHON in python3.14 python3.13 python3.12 python3 python; do
    if "$PYTHON" -c "import sys; sys.exit(sys.version_info < (3, 12))" 2>/dev/null; then
        "$PYTHON" -m venv venv || exit 1
        if [ -x venv/bin/python ]; then VENV=venv/bin/python; else VENV=venv/Scripts/python.exe; fi
        "$VENV" -m pip install -r requirements.txt || exit 1
        echo "Done. Next, run ./Test_Installation.sh"
        exit 0
    fi
done
echo "Python 3.12 or newer is needed. Get it from python.org, then run this again."
exit 1
