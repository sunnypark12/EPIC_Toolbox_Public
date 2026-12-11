"""
Joint power over the gait cycle (W/kg) for stroke participants, paretic and non-paretic.

    python Analysis_Modules/Joint_Power/Power_ST.py --subject ST04 --task normal_walk_1_0-3
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from Analysis_Modules.Joint_Power import Joint_Power_Analysis as analysis
from EPIC_Core.Data import MissingDataError


def main():
    args = analysis.parse_arguments("Joint power of the paretic and non-paretic limbs.", subject="ST04")
    try:
        analysis.run_power(args, analysis.limb_labels(args.subject, args.data_root))
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
