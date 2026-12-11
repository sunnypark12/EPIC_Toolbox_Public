"""
Positive, negative and net mechanical work of each joint per stride (J/kg).

    python Analysis_Modules/Joint_Power/Joint_Work.py --subject ST04 --task normal_walk_1_0-3
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import matplotlib.pyplot as plt
import numpy as np

from Analysis_Modules.Joint_Power import Joint_Power_Analysis as analysis
from EPIC_Core import Plotting
from EPIC_Core.Data import MissingDataError, output_path


def plot_work(summary, title):
    """Positive (up), negative (down) and net (diamond) work per joint and limb."""
    joints = summary.index.unique("joint")
    limbs = summary.index.unique("limb")
    width = 0.8 / len(limbs)
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axhline(0, color="0.3", lw=0.8)
    for i, limb in enumerate(limbs):
        rows = summary.xs(limb, level="limb").reindex(joints)
        x = np.arange(len(joints)) + (i - (len(limbs) - 1) / 2) * width
        for kind in ("positive", "negative"):
            ax.bar(x, rows[f"{kind}_mean"], width * 0.92, yerr=rows[f"{kind}_std"], capsize=3,
                   color=analysis.limb_color(limb), ecolor="0.3", error_kw={"lw": 1},
                   label=limb if kind == "positive" else None)
        ax.plot(x, rows["net_mean"], "D", color="white", mec="black", ms=6,
                label="Net" if i == len(limbs) - 1 else None)
    ax.set_xticks(np.arange(len(joints)), joints)
    ax.set_ylabel("Work per stride (J/kg)")
    ax.set_title(title)
    ax.legend(frameon=False)
    fig.tight_layout()
    return fig


def run(args):
    power, strides = analysis.load_power(args.subject, args.task, args.data_root)
    if args.subject.startswith("AB"):
        labels = {"l": "Left", "r": "Right"}
    else:
        labels = analysis.limb_labels(args.subject, args.data_root)
    table = analysis.work_table(power, strides, labels)
    summary = analysis.summarise_work(table)
    print("Work per stride (J/kg)")
    print(summary.round(3).to_string())

    stem = f"{args.subject}_{args.task}_work"
    table_file = output_path("joint_power", f"{stem}_J_per_kg.csv")
    table.to_csv(table_file, index=False)
    fig = plot_work(summary, f"{args.subject} {args.task}: joint work, mean and SD over strides")
    figure_file = output_path("joint_power", f"{stem}.png")
    Plotting.save(fig, figure_file)
    print(f"Saved {table_file}")
    if not args.no_show:
        plt.show()


def main():
    args = analysis.parse_arguments("Joint work per stride in J/kg.", subject="ST04")
    try:
        run(args)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
