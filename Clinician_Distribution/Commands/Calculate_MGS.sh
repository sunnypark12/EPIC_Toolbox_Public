#!/bin/bash
# Multifeature gait score, from the gait mat data named in Settings.sh
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
if [ -z "$WALKWAY_PATIENT" ]; then
    echo "Needs additional data: set WALKWAY_PATIENT in Settings.sh"
    exit 1
fi
"$PYTHON" Analysis_Modules/Biomechanics/Modified_MGS_AB.py --subject-file "$WALKWAY_PATIENT" \
    --reference-files "${HEALTHY[@]}"
