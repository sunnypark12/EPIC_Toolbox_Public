"""
Gait deviation index from joint moments (N·m/kg) instead of joint angles.

Uses the moments in the dataset: hip (three directions), knee, ankle and subtalar, for
each limb, against the able-bodied subjects (AB01-AB05). The calculation is shared with
GDI_Calculator.py and lives in EPIC_Core/Scores.py.

    python Analysis_Modules/Biomechanics/Modified_GDI.py --subject ST04 --task normal_walk_1_0-3
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Analysis_Modules.Biomechanics.GDI_Calculator import main

if __name__ == "__main__":
    main(signal="moment")
