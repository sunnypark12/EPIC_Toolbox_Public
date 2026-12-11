#!/bin/bash
# Signals over time: ./Plot_Stroke_Individual.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Plot_Stroke/Plot_Individual_Sensor.py --subject "$SUBJECT" --task "$TASK"
