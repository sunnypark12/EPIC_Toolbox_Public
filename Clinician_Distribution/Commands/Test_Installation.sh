#!/bin/bash
# Run every tool on made-up data (about a minute)
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
unset EPIC_DATA_ROOT
"$PYTHON" Examples/Run_All.py && echo "The toolbox works."
