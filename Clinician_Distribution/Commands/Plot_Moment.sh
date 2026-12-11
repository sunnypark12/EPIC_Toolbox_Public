#!/bin/bash
# Joint moments: ./Plot_Moment.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Plot_Stroke/Plot_Moment.py --subject "$SUBJECT" --task "$TASK"
