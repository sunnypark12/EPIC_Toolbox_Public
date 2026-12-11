#!/bin/bash
# One stroke survivor against all able-bodied people: ./Compare_Groups.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Visualization/Comparison.py --stroke "$SUBJECT" --task "$TASK"
