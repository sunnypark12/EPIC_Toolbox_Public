"""
Gait deviation index from joint angles, for one person against able-bodied subjects.

    python Analysis_Modules/Biomechanics/GDI_Calculator.py --subject ST04 --task normal_walk_1_0-3

Modified_GDI.py does the same from joint moments.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from EPIC_Core.Data import MissingDataError, add_data_root_argument, list_subjects
from EPIC_Core.Scores import gait_deviation


def main(signal="angle"):
    parser = argparse.ArgumentParser(description=f"Gait deviation index from joint {signal}s")
    parser.add_argument("--subject", default="ST04")
    parser.add_argument("--task", default="normal_walk_1_0-3")
    parser.add_argument("--controls", nargs="+", help="able-bodied subjects (default: all AB*)")
    add_data_root_argument(parser)
    args = parser.parse_args()
    try:
        controls = args.controls or list_subjects(args.data_root, "AB")
        print(gait_deviation(args.subject, controls, args.task, signal, args.data_root))
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
