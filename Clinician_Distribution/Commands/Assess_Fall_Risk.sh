#!/bin/bash
# Fall-risk indicators: ./Assess_Fall_Risk.sh ST04
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
WALKWAY=()
if [ -n "$WALKWAY_PATIENT" ]; then
    WALKWAY=(--walkway-file "$WALKWAY_PATIENT" --walkway-reference "${HEALTHY[@]}")
fi
"$PYTHON" Analysis_Modules/Fall_Risk/Fall_Risk_Assessment.py --subject "$SUBJECT" "${WALKWAY[@]}"
