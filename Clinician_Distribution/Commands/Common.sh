# Shared by every command; not run on its own.
COMMANDS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLBOX="$(cd "$COMMANDS/../.." && pwd)"
source "$COMMANDS/../Settings.sh"
cd "$TOOLBOX" || exit 1  # folders in Settings.sh may be relative to the toolbox
SUBJECT="${1:-$SUBJECT}"
TASK="${2:-$TASK}"
if [ -n "$DATA_FOLDER" ]; then export EPIC_DATA_ROOT="$DATA_FOLDER"; fi
HEALTHY=()
if [ -n "$WALKWAY_HEALTHY" ]; then
    for person in "$WALKWAY_HEALTHY"/*; do
        if [ -e "$person" ]; then HEALTHY+=("$person"); fi
    done
fi

PYTHON="$TOOLBOX/venv/bin/python"
if [ ! -x "$PYTHON" ]; then PYTHON="$TOOLBOX/venv/Scripts/python.exe"; fi  # Windows
if [ ! -x "$PYTHON" ]; then
    echo "Please run ./Install.sh first."
    exit 1
fi
