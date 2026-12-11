#!/bin/bash
# Gait deviation index: ./Calculate_GDI.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Analysis_Modules/Biomechanics/GDI_Calculator.py --subject "$SUBJECT" --task "$TASK"
echo
"$PYTHON" Analysis_Modules/Biomechanics/Modified_GDI.py --subject "$SUBJECT" --task "$TASK"
