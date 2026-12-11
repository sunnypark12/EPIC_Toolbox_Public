#!/bin/bash
# Average the people and task named in Settings.sh
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Intra_Inter_Subject/Main.py --mode inter --subjects "$FIRST_SUBJECT" "$LAST_SUBJECT" \
    --task "$TASK" --sensor "$SIGNAL"
