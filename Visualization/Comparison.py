"""
Able-bodied and stroke groups in one figure, with stroke split into paretic and
non-paretic limbs, over the gait cycle.

    python Visualization/Comparison.py --task normal_walk_1_0-3
    python Visualization/Comparison.py --task normal_walk_1_0-3 --stroke ST04 --able-bodied AB01 AB03

Moments and power are per kg of body mass. --units Nm skips that, for subjects whose
mass is unknown, but then body size affects the comparison. Signs follow the paper:
angles positive in hip/knee flexion and dorsiflexion; moments positive in hip/knee
extension and plantarflexion; power positive for generation.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt

from EPIC_Core.Curves import ABLE_BODIED, NON_PARETIC, PARETIC, average, trial_curves
from EPIC_Core import Plotting
from EPIC_Core.Data import MissingDataError, add_data_root_argument, list_subjects, output_path

STYLE = {
    ABLE_BODIED: ("Able-bodied", Plotting.ABLE_BODIED, "--"),
    NON_PARETIC: ("Stroke, non-paretic", Plotting.NON_PARETIC, "-"),
    PARETIC: ("Stroke, paretic", Plotting.PARETIC, "-"),
}
# signal: (row label, [(title, variable, sign that gives the paper's convention)])
ROWS = {
    "angle": ("Angle (deg)", [("Hip", "hip_flexion", 1), ("Knee", "knee_angle", -1),
                              ("Ankle", "ankle_angle", 1)]),
    "moment": ("Moment", [("Hip", "hip_flexion_moment", -1), ("Knee", "knee_angle_moment", 1),
                          ("Ankle", "ankle_angle_moment", -1)]),
    "power": ("Power", [("Hip", "hip_flexion_power", 1), ("Knee", "knee_power", 1),
                        ("Ankle", "ankle_power", 1)]),
}


def collect(subjects, task, signal, root, per_kg):
    """Curves for each subject, and messages for what could not be used."""
    trials, problems = [], []
    for subject in subjects:
        try:
            trial = trial_curves(subject, task, signal, root, per_kg)
            trials.append(trial)
            problems += trial.notes
        except MissingDataError as error:
            problems.append(f"{subject} {signal}: {error}")
    return trials, problems


def compare_groups(stroke, able_bodied, task, root=None, per_kg=True):
    """Draw the figure. Returns (figure, messages about missing data)."""
    fig, axes = plt.subplots(3, 3, figsize=(13, 10), sharex=True)
    messages, handles, approximate = [], {}, False
    for row, (signal, (label, panels)) in zip(axes, ROWS.items()):
        groups = {}
        for subjects in (able_bodied, stroke):
            trials, problems = collect(subjects, task, signal, root, per_kg)
            messages += problems
            approximate |= any("moments" in t.sources for t in trials)
            groups.update(average(trials))
        unit = {"moment": " (N·m/kg)" if per_kg else " (N·m)",
                "power": " (W/kg)" if per_kg else " (W)"}.get(signal, "")
        for ax, (title, variable, sign) in zip(row, panels):
            absent = []
            for limb, (name, color, line) in STYLE.items():
                curve = groups.get(limb, {}).get(variable)
                if curve is None:
                    absent.append(name)
                    continue
                x, mean, sd = curve["gait_percent"], sign * curve["mean"], curve["sd"]
                ax.fill_between(x, mean - sd, mean + sd, color=color, alpha=0.15, lw=0)
                text = f"{name} (n = {curve['n'].iloc[0]})"
                handles[limb], = ax.plot(x, mean, line, color=color, lw=2, label=text)
            if absent:
                ax.text(0.98, 0.02, "needs additional data:\n" + "\n".join(absent), fontsize=8,
                        ha="right", va="bottom", transform=ax.transAxes, color="gray",
                        bbox={"facecolor": "white", "alpha": 0.8, "lw": 0, "pad": 1})
            ax.axhline(0, color="lightgray", lw=0.8, zorder=0)
            ax.set_xlim(0, 100)
            if signal == "angle":
                ax.set_title(title)
        row[0].set_ylabel(label + unit)
    for ax in axes[-1]:
        ax.set_xlabel("Gait cycle (%)")
    if not handles:
        plt.close(fig)
        raise MissingDataError("; ".join(dict.fromkeys(messages)))
    ordered = [handles[limb] for limb in STYLE if limb in handles]
    fig.legend(handles=ordered, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 0.955), frameon=False)
    fig.suptitle(f"{task}: able-bodied and stroke" + ("" if per_kg else " (not scaled to body mass)"))
    caption = "Bands: ±1 SD between people, or between strides when n = 1."
    if approximate:
        caption += " Some heel strikes were estimated from hip moments (no force file)."
    fig.text(0.5, 0.005, caption, ha="center", fontsize=9, color="gray")
    fig.tight_layout(rect=(0, 0.02, 1, 0.94))
    return fig, list(dict.fromkeys(messages))


def main():
    parser = argparse.ArgumentParser(description="Compare able-bodied and stroke groups")
    parser.add_argument("--stroke", nargs="+", help="default: all ST*")
    parser.add_argument("--able-bodied", nargs="+", help="default: all AB*")
    parser.add_argument("--task", default="normal_walk_1_0-3")
    parser.add_argument("--units", choices=["per_kg", "Nm"], default="per_kg")
    parser.add_argument("--no-show", action="store_true")
    add_data_root_argument(parser)
    args = parser.parse_args()
    Plotting.start(args.no_show)
    try:
        fig, messages = compare_groups(
            args.stroke or list_subjects(args.data_root, "ST"),
            args.able_bodied or list_subjects(args.data_root, "AB"),
            args.task, args.data_root, args.units == "per_kg",
        )
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
        return
    for message in messages:
        print(f"Data note: {message}")
    path = output_path("comparison", f"{args.task}_AB_vs_ST_{args.units}.png")
    Plotting.save(fig, path)
    if not args.no_show:
        plt.show()


if __name__ == "__main__":
    main()
