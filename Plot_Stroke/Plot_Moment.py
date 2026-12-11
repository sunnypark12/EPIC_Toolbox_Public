"""
Joint moments of one trial over the gait cycle: mean and SD of each limb's strides.

    python Plot_Stroke/Plot_Moment.py --subject ST04 --task normal_walk_1_0-3

Moments are low-pass filtered and in N·m/kg (N·m if the body mass is unknown), with the
paper's signs: extension and plantarflexion point up.

Author: Sunho Park
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from EPIC_Core.Plotting import limb_style
from Plot_Stroke import Plot_Common as common


def main():
    args = common.parse_args("Plot joint moments over the gait cycle.")
    found = common.find_strides(args)
    limbs = limb_style(args.subject, args.data_root)
    common.show_or_save(args, {"Moment": common.signal_pages(args, "moment", found, limbs)})


if __name__ == "__main__":
    main()
