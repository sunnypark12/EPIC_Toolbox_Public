"""
Signals of one trial played in real time (1 second of data takes 1 second).

    python Plot_Stroke/Plot_Individual_Sensor_Animated.py --subject ST04 --task normal_walk_1_0-3 --signal angle

The same window as Plot_Individual_Sensor.py, already playing. Use Play and Stop, and
change tabs to play another signal.

Author: Sunho Park
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Plot_Stroke.Plot_Individual_Sensor import main

if __name__ == "__main__":
    main(play=True)
