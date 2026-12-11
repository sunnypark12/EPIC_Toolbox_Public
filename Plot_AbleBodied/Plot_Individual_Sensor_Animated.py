"""
EPIC Toolbox - Animated Time-Series Plots (Able-Bodied)

Same figures as Plot_Stroke/Plot_Individual_Sensor_Animated.py, with the limbs labelled Left/Right.

    python Plot_AbleBodied/Plot_Individual_Sensor_Animated.py --subject AB02 --task normal_walk_1_0-6

Author: Sunho Park
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Plot_Stroke.Plot_Individual_Sensor import main

if __name__ == "__main__":
    main(stroke=False, play=True)
