"""
Signals of one trial over time, with the heel strikes marked.

    python Plot_Stroke/Plot_Individual_Sensor.py --subject ST04 --task normal_walk_1_0-3 --signal angle

One window opens with a tab per signal, showing the first 10 seconds. Scroll or zoom to
see the rest. Its Save buttons, or --no-show, write
PNG and PDF files to Outputs/plots/<subject>/<task>/.

Author: Sunho Park
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from EPIC_Core.Plotting import limb_style
from Plot_Stroke import Plot_Common as common


def main(stroke=True, play=False):
    args = common.parse_args("Plot each signal over time.", stroke, choose_signals=True)
    found = common.find_strides(args)
    limbs = limb_style(args.subject, args.data_root)
    common.show_or_save(args, {
        common.SIGNAL_NAMES[signal]: common.signal_pages(args, signal, found, limbs, over_time=True)
        for signal in args.signal
    }, play)


if __name__ == "__main__":
    main()
