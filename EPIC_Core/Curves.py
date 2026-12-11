"""Stride-averaged curves per limb, ready to compare between limbs, people and groups."""

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .Data import MissingDataError, load_moments, load_signal, paretic_side
from .Gait import (
    N_POINTS, heel_strikes, heel_strikes_from_moments, is_walking, normalise_strides, strides,
)
from .Kinetics import joint_power
from .Sync import align_wearable

MIN_STRIDES = 3
WEARABLES = ("imu", "insole")
ESTIMATED = "no force data, heel strikes estimated from the hip moment"
PARETIC, NON_PARETIC, ABLE_BODIED = "paretic", "non_paretic", "able_bodied"


def is_stroke(subject):
    return subject.upper().startswith("ST")


def split_side(column):
    """('hip_flexion_moment', 'l') from 'hip_flexion_l_moment'; side None if unsided."""
    match = re.match(r"(.+)_([lr])(_moment|_velocity)?$", column)
    if match:
        return match.group(1) + (match.group(3) or ""), match.group(2)
    match = re.match(r"([LR])([A-Z].*)$", column)
    if match:
        return match.group(2), match.group(1).lower()
    return column, None


def limbs(subject, root=None):
    """{'l': label, 'r': label} with labels paretic / non_paretic / able_bodied."""
    if not is_stroke(subject):
        return {"l": ABLE_BODIED, "r": ABLE_BODIED}
    side = paretic_side(subject, root)
    return {s: PARETIC if s == side else NON_PARETIC for s in "lr"}


def trial_strides(subject, task, side, root=None):
    """Stride (start, end) times, and whether they came from 'forces' or 'moments'."""
    if not is_walking(task) and side == "l":
        print(f"Caution: {task} has no gait cycle; its curves run from one foot loading to the next")
    try:
        found = strides(heel_strikes(load_signal(subject, task, "grf", root), side))
        source = "forces"
    except MissingDataError as force_error:  # no force file, or this side of it is empty
        try:
            moments = load_signal(subject, task, "moment", root)
            found = strides(heel_strikes_from_moments(moments, side))
        except MissingDataError as error:
            raise MissingDataError(f"{force_error}; {error}") from error
        source = "moments"
    if len(found) < MIN_STRIDES:
        raise MissingDataError(
            f"at least {MIN_STRIDES} strides in {subject}/{task} ({side.upper()} limb has "
            f"{len(found)}); this needs a walking trial"
        )
    return found, source


def load_table(subject, task, signal, root=None, per_kg=True):
    """Load a signal on the OpenSim clock with consistent units."""
    if signal in ("moment", "moment_filt"):
        return load_moments(subject, task, root, per_kg)
    if signal == "power":
        return joint_power(
            load_signal(subject, task, "angle", root), load_moments(subject, task, root, per_kg)
        )
    table = load_signal(subject, task, signal, root)
    if signal in WEARABLES:
        table = align_wearable(table, load_signal(subject, task, "angle", root)["time"])
    return table


@dataclass
class TrialCurves:
    """means[limb][variable] is the mean stride of one person (N_POINTS values)."""

    subject: str
    means: dict = field(default_factory=dict)
    sds: dict = field(default_factory=dict)
    n_strides: dict = field(default_factory=dict)
    sources: set = field(default_factory=set)
    notes: list = field(default_factory=list)


def trial_curves(subject, task, signal, root=None, per_kg=True):
    """Mean stride of every sided variable. Each limb uses its own heel strikes."""
    table = load_table(subject, task, signal, root, per_kg)
    labels = limbs(subject, root)
    result = TrialCurves(subject)
    pooled = {}
    for side, label in labels.items():
        try:
            stride_list, source = trial_strides(subject, task, side, root)
        except MissingDataError as error:
            result.notes.append(f"{subject} {side.upper()} limb: {error}")
            continue
        result.sources.add(source)
        if source == "moments":
            result.notes.append(f"{subject}/{task} {side.upper()} limb: {ESTIMATED}")
        for column in table.columns:
            base, column_side = split_side(column)
            if column_side != side:
                continue
            curves = normalise_strides(table["time"], table[column], stride_list)
            if len(curves):
                pooled.setdefault(label, {}).setdefault(base, []).append(curves)
    for label, variables in pooled.items():
        # An able-bodied person's two limbs count equally towards their mean.
        result.means[label] = {b: np.mean([c.mean(0) for c in v], axis=0) for b, v in variables.items()}
        result.sds[label] = {b: np.concatenate(v).std(0) for b, v in variables.items()}
        result.n_strides[label] = {b: sum(len(c) for c in v) for b, v in variables.items()}
    if not result.means:
        raise MissingDataError(
            "; ".join(result.notes) or f"usable left/right {signal} data in {subject}/{task}"
        )
    return result


def average(trials):
    """Average people (or tasks): mean of each one's mean stride, SD between them.

    Returns {limb: {variable: DataFrame(gait_percent, mean, sd, n)}}. With a single
    entry the SD is between strides.
    """
    out = {}
    for label in {limb for t in trials for limb in t.means}:
        have = [t for t in trials if label in t.means]
        for variable in {v for t in have for v in t.means[label]}:
            stack = [t.means[label][variable] for t in have if variable in t.means[label]]
            if len(stack) > 1:
                sd = np.std(stack, axis=0, ddof=1)
            else:
                sd = next(t.sds[label][variable] for t in have if variable in t.sds[label])
            out.setdefault(label, {})[variable] = pd.DataFrame(
                {
                    "gait_percent": np.linspace(0, 100, N_POINTS),
                    "mean": np.mean(stack, axis=0),
                    "sd": sd,
                    "n": len(stack),
                }
            )
    return out
