#!/bin/bash
# Averages, by answering questions
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Intra_Inter_Subject/Run_Analysis.py
