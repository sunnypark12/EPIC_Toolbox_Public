#!/bin/bash
# Joint power and work: ./Calculate_Joint_Power.sh ST04 normal_walk_1_0-3
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
if [[ "$SUBJECT" == AB* ]]; then SCRIPT=Power_AB.py; else SCRIPT=Power_ST.py; fi
"$PYTHON" "Analysis_Modules/Joint_Power/$SCRIPT" --subject "$SUBJECT" --task "$TASK"
"$PYTHON" Analysis_Modules/Joint_Power/Joint_Work.py --subject "$SUBJECT" --task "$TASK"
