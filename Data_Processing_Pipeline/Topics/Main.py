"""
Demo of the pipeline on a real trial: load, align, segment, time-normalise, average, save.

    python Data_Processing_Pipeline/Topics/Main.py --subject ST04 --task normal_walk_1_0-3

Author: Sunho Park
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from Data_Processing_Pipeline.Processing.Trial_Consolidator import TrialConsolidator
from Data_Processing_Pipeline.Topics import (
    average, findTimes, plot_segmented_gait_cycles, segment_gait_cycles,
)
from EPIC_Core import Plotting
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, load_moments, load_signal, output_path,
)
from EPIC_Core.Gait import N_POINTS, vertical_force


def run(args):
    trial = (args.subject, args.task, args.data_root)
    side = args.foot[0]

    angles = load_signal(args.subject, args.task, "angle", args.data_root)
    grf = load_signal(args.subject, args.task, "grf", args.data_root)
    data = TrialConsolidator(angles, load_moments(*trial)).align_data()
    print(f"Loaded {len(data)} rows of angles and moments and {len(grf)} rows of force")

    segments = segment_gait_cycles(data, grf, foot=args.foot)
    if not segments:
        raise MissingDataError(f"at least two {args.foot} heel strikes in the trial")
    print(f"Found {len(segments)} {args.foot} gait cycles")

    force = vertical_force(grf, side)
    contacts = findTimes(lambda df: force > 50, grf)
    # The first and last contacts can be cut off by the edges of the trial.
    stance = [end - start for start, end in contacts[1:-1] if end - start > 0.15]
    if stance:
        print(f"Mean {args.foot} contact time: {np.mean(stance):.2f} s")

    columns = [f"{joint}_{side}" for joint in ("hip_flexion", "knee_angle", "ankle_angle")]
    columns += [f"{column}_moment" for column in columns]
    percent = np.linspace(0, 100, N_POINTS)
    cycles = [
        pd.DataFrame({c: np.interp(percent, s["Gait_Percent"], s[c]) for c in columns})
        for s in segments
    ]
    mean, sd, _, _ = average(cycles)
    curves = pd.DataFrame({"Gait_Percent": percent})
    for column in columns:
        curves[f"{column}_mean"], curves[f"{column}_sd"] = mean[column], sd[column]

    stem = f"{args.subject}_{args.task}_{args.foot}"
    cycles_file = output_path("pipeline", f"{stem}_gait_cycles.csv")
    TrialConsolidator.merge_gait_cycles(segments).to_csv(cycles_file, index=False)
    curves_file = output_path("pipeline", f"{stem}_mean_cycle.csv")
    curves.to_csv(curves_file, index=False)

    knee = f"knee_angle_{side}"  # OpenSim counts knee flexion as negative; the figure shows it up
    flexion_up = [s.assign(**{knee: -s[knee]}) for s in segments]
    fig = plot_segmented_gait_cycles(flexion_up, knee, "Knee flexion (deg)")
    ax = fig.axes[0]
    ax.set_title(f"{args.subject} {args.task}: {args.foot} knee, {len(segments)} gait cycles")
    ax.plot(percent, -mean[knee], color="black", lw=2, label="Mean")
    ax.legend(frameon=False)
    figure_file = output_path("pipeline", f"{stem}_knee_angle.png")
    Plotting.save(fig, figure_file)
    for path in (cycles_file, curves_file):
        print(f"Saved {path}")


def main():
    parser = argparse.ArgumentParser(description="Segment a trial into gait cycles and average them.")
    parser.add_argument("--subject", default="ST04", help="default: ST04")
    parser.add_argument("--task", default="normal_walk_1_0-3", help="default: normal_walk_1_0-3")
    parser.add_argument("--foot", choices=["left", "right"], default="left")
    add_data_root_argument(parser)
    parser.add_argument("--no-show", action="store_true", help="save the figure without opening it")
    args = parser.parse_args()
    Plotting.start(args.no_show)
    try:
        run(args)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
        return
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
