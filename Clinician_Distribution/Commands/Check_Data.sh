#!/bin/bash
# Check one person's data: ./Check_Data.sh ST04
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Check_Data.py --subjects "$SUBJECT"
