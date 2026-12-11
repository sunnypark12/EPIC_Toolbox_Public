#!/bin/bash
# Average one person's tasks: ./Intra_Subject_Analysis.sh ST04
source "$(dirname "${BASH_SOURCE[0]}")/Common.sh"
"$PYTHON" Intra_Inter_Subject/Main.py --mode intra --subject "$SUBJECT" --sensor "$SIGNAL"
