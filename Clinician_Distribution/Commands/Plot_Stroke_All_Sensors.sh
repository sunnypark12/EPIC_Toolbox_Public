#!/bin/bash
# Every signal over the gait cycle: ./Plot_Stroke_All_Sensors.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Plot_Stroke/Plot_All_Sensors.py --subject "$SUBJECT" --task "$TASK"
