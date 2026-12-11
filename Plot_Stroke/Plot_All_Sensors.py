"""
Every signal of one trial over the gait cycle: mean and SD of each limb's strides.

    python Plot_Stroke/Plot_All_Sensors.py --subject ST04 --task normal_walk_1_0-3

Each limb is cut into strides at its own heel strikes (vertical force above 50 N). One
window opens with a tab per signal. Its Save buttons, or --no-show, write
PNG and PDF files to Outputs/plots/<subject>/<task>/.

Author: Sunho Park
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from EPIC_Core.Plotting import limb_style
from Plot_Stroke import Plot_Common as common


def main(stroke=True):
    args = common.parse_args("Plot every signal over the gait cycle.", stroke, choose_signals=True)
    found = common.find_strides(args)
    limbs = limb_style(args.subject, args.data_root)
    tabs = {}
    if any(f.strides for f in found.values()):
        tabs = {common.SIGNAL_NAMES[s]: common.signal_pages(args, s, found, limbs) for s in args.signal}
    tabs["Heel strikes"] = common.heel_strike_pages(args, found, limbs)
    common.show_or_save(args, tabs)


if __name__ == "__main__":
    main()
