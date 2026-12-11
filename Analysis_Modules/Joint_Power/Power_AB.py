"""
Joint power over the gait cycle (W/kg) for able-bodied participants, left and right.

    python Analysis_Modules/Joint_Power/Power_AB.py --subject AB02 --task normal_walk_1_0-6
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from Analysis_Modules.Joint_Power import Joint_Power_Analysis as analysis
from EPIC_Core.Data import MissingDataError


def main():
    args = analysis.parse_arguments("Joint power of the left and right limbs.", subject="AB02")
    try:
        analysis.run_power(args, {"l": "Left", "r": "Right"})
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
