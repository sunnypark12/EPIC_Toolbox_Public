"""Joint power per limb and stride, shared by Power_AB.py, Power_ST.py and Joint_Work.py."""

import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from EPIC_Core import Gait, Plotting
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, load_moments, load_signal, output_path, paretic_side,
)
from EPIC_Core.Kinetics import joint_power, work_per_stride

JOINT_NAMES = {
    "hip_flexion_power": "Hip flexion",
    "hip_adduction_power": "Hip adduction",
    "hip_rotation_power": "Hip rotation",
    "knee_power": "Knee",
    "ankle_power": "Ankle",
    "subtalar_power": "Subtalar",
}
SAGITTAL = ["hip_flexion_power", "knee_power", "ankle_power"]


def limb_color(label):
    """Colour of a limb from its label, such as 'Paretic (right)'."""
    return {"Paretic": Plotting.PARETIC, "Non-paretic": Plotting.NON_PARETIC,
            "Left": Plotting.LEFT, "Right": Plotting.RIGHT}[label.split(" (")[0]]


def parse_arguments(description, subject):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--subject", default=subject, help=f"default: {subject}")
    parser.add_argument("--task", default="normal_walk_1_0-3", help="default: normal_walk_1_0-3")
    add_data_root_argument(parser)
    parser.add_argument("--no-show", action="store_true", help="save the figure without opening it")
    args = parser.parse_args()
    Plotting.start(args.no_show)
    return args


def find_strides(subject, task, moments, side, root=None):
    """Strides from the force plates, else from the hip abduction moment."""
    if not Gait.is_walking(task) and side == "l":
        print(f"Caution: {task} has no gait cycle; its curves run from one foot loading to the next")
    try:
        events = Gait.heel_strikes(load_signal(subject, task, "grf", root), side)
        return Gait.strides(events)
    except MissingDataError as error:
        events = Gait.heel_strikes_from_moments(moments, side)
        print(f"{error}: strides are estimated from the hip abduction moment")
        return Gait.strides(events)


def load_power(subject, task, root=None):
    """Joint power in W/kg and the strides of each limb that has both."""
    angles = load_signal(subject, task, "angle", root)
    moments = load_moments(subject, task, root)
    power = joint_power(angles, moments)
    strides = {}
    for side, name in (("l", "left"), ("r", "right")):
        columns = [f"{joint}_{side}" for joint in JOINT_NAMES if f"{joint}_{side}" in power]
        if not columns or not np.isfinite(power[columns]).any(axis=None):
            print(f"Needs additional data: {name} moments and angles; the {name} limb is left out")
            continue
        found = find_strides(subject, task, moments, side, root)
        if found:
            strides[side] = found
    if not strides:
        raise MissingDataError("at least one complete stride with moments and angles")
    return power, strides


def limb_labels(subject, root=None):
    """Paretic / Non-paretic if the paretic side is on record, else Left / Right."""
    try:
        paretic = paretic_side(subject, root)
    except MissingDataError as error:
        print(f"Needs additional data: {error}. Limbs are labelled Left and Right.")
        return {"l": "Left", "r": "Right"}
    side_names = {"l": "left", "r": "right"}
    return {
        side: f"{'Paretic' if side == paretic else 'Non-paretic'} ({side_names[side]})"
        for side in "lr"
    }


def power_curves(power, strides):
    """{(joint, side): array (strides, 101)} in W/kg."""
    curves = {}
    for side, limb_strides in strides.items():
        for joint in JOINT_NAMES:
            column = f"{joint}_{side}"
            if column in power:
                values = Gait.normalise_strides(power["time"], power[column], limb_strides)
                if len(values):
                    curves[joint, side] = values
    return curves


def work_table(power, strides, labels):
    """Work per stride in J/kg, one row per joint, limb and stride."""
    tables = []
    for side, limb_strides in strides.items():
        for joint, name in JOINT_NAMES.items():
            column = f"{joint}_{side}"
            if column not in power:
                continue
            work = work_per_stride(power["time"], power[column], limb_strides)
            if work.empty:
                continue
            work.insert(0, "stride", np.arange(1, len(work) + 1))
            work.insert(0, "limb", labels[side])
            work.insert(0, "joint", name)
            tables.append(work)
    if not tables:
        raise MissingDataError("strides without gaps in joint power")
    return pd.concat(tables, ignore_index=True)


def summarise_work(table):
    """Mean and SD over strides, in J/kg per stride."""
    groups = table.groupby(["joint", "limb"], sort=False)
    summary = groups[["positive", "negative", "net"]].agg(["mean", "std"])
    summary.columns = [f"{kind}_{stat}" for kind, stat in summary.columns]
    summary["strides"] = groups.size()
    return summary


def plot_power(curves, labels, title):
    """Mean and SD of sagittal joint power over the gait cycle, one panel per joint."""
    percent = np.linspace(0, 100, Gait.N_POINTS)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, joint in zip(axes, SAGITTAL):
        ax.axhline(0, color="0.6", lw=0.8)
        for side in "lr":
            if (joint, side) not in curves:
                continue
            values, color = curves[joint, side], limb_color(labels[side])
            mean, sd = values.mean(axis=0), values.std(axis=0)
            ax.fill_between(percent, mean - sd, mean + sd, color=color, alpha=0.2, lw=0)
            ax.plot(percent, mean, color=color, lw=2, label=f"{labels[side]}, {len(values)} strides")
        ax.set_title(JOINT_NAMES[joint])
        ax.set_xlabel("Gait cycle (%)")
        ax.set_xlim(0, 100)
    axes[0].set_ylabel("Joint power (W/kg)\nabsorption (-)   generation (+)")
    handles, names = axes[0].get_legend_handles_labels()
    fig.suptitle(title)
    fig.legend(handles, names, loc="lower center", ncol=2, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    return fig


def run_power(args, labels):
    power, strides = load_power(args.subject, args.task, args.data_root)
    summary = summarise_work(work_table(power, strides, labels))
    print("Work per stride (J/kg)")
    print(summary.round(3).to_string())

    title = f"{args.subject} {args.task}: joint power, mean and SD over strides"
    fig = plot_power(power_curves(power, strides), labels, title)
    kind = "left_right" if labels["l"] == "Left" else "paretic"
    path = output_path("joint_power", f"{args.subject}_{args.task}_power_{kind}.png")
    Plotting.save(fig, path)
    if not args.no_show:
        plt.show()
