"""Stride detection and time normalisation. Everything is in seconds, never rows,
because force plates and joint data can have different sampling rates."""

import re

import numpy as np

from .Data import MissingDataError
from .Signals import butter_lowpass, sampling_rate

N_POINTS = 101  # 0..100 % of the gait cycle


def vertical_force(grf, side):
    """Vertical force column for side 'l' or 'r'."""
    column = f"{side.upper()}ForceY_Vertical"
    if column not in grf.columns:
        raise MissingDataError(f"force file has no column {column}")
    if not np.isfinite(grf[column]).any():
        raise MissingDataError(f"{column} is empty")
    return grf[column].to_numpy(dtype=float)


def _contacts(on, fs, min_gap_s, min_contact_s):
    """[start, stop] rows of each contact, ignoring brief gaps and brief contacts."""
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    contacts = []
    for start, stop in zip(edges[::2], edges[1::2]):
        if contacts and start - contacts[-1][1] < min_gap_s * fs:
            contacts[-1][1] = stop
        else:
            contacts.append([start, stop])
    # A contact already under way in the first row has no visible heel strike.
    return np.array(
        [c for c in contacts if c[0] > 0 and c[1] - c[0] >= min_contact_s * fs], dtype=int
    ).reshape(-1, 2)


def heel_strikes(grf, side, threshold=50.0, min_gap_s=0.1, min_contact_s=0.15):
    """Heel-strike times (s): vertical force rising through `threshold` newtons."""
    time = grf["time"].to_numpy(dtype=float)
    force = np.nan_to_num(vertical_force(grf, side))
    contacts = _contacts(force > threshold, sampling_rate(time), min_gap_s, min_contact_s)
    return time[contacts[:, 0]]


def toe_off_percent(grf, side, stride_list, threshold=50.0, min_gap_s=0.1, min_contact_s=0.15):
    """Mean toe-off, in % of the gait cycle: when the force falls below the threshold.

    None if no stride has one.
    """
    time = grf["time"].to_numpy(dtype=float)
    force = np.nan_to_num(vertical_force(grf, side))
    contacts = _contacts(force > threshold, sampling_rate(time), min_gap_s, min_contact_s)
    ends = {time[a]: time[min(b, len(time) - 1)] for a, b in contacts}
    percent = [100 * (ends[a] - a) / (b - a) for a, b in stride_list if a in ends and ends[a] < b]
    return float(np.mean(percent)) if percent else None


def heel_strikes_from_moments(moments, side):
    """Approximate heel strikes when there is no force file.

    Uses the hip abduction moment, which appears when the limb takes weight. Against
    force plates (ST04, ST01) these events are up to about 0.1 s late but regular.
    """
    column = f"hip_adduction_{side}_moment"
    if column not in moments or not np.isfinite(moments[column]).any():
        raise MissingDataError(f"{column} is empty, so strides cannot be found")
    time = moments["time"].to_numpy(dtype=float)
    fs = sampling_rate(time)
    load = -np.nan_to_num(butter_lowpass(moments[column].to_numpy(), fs, cutoff=10, order=4))
    on = load > 0.3 * np.percentile(load, 90)
    return time[_contacts(on, fs, 0.1, 0.25)[:, 0]]


def is_walking(task):
    """False for tasks without a gait cycle, where foot loading is not a heel strike."""
    return not re.match(r"(sit_to_stand|quiet_stand|tai_?chi)", task, flags=re.IGNORECASE)


def strides(events, tolerance=0.3, longest=4.0):
    """(start, end) pairs, dropping any that differ from the median by > tolerance.

    Gaps above `longest` seconds are never strides: on curbs, for example, the foot lands on
    the force plate once per pass, and the next landing is a lap later.
    """
    events = np.asarray(events, dtype=float)
    duration = np.diff(events)
    possible = duration <= longest
    if not possible.any():
        return []
    keep = possible & (np.abs(duration / np.median(duration[possible]) - 1) <= tolerance)
    return [(a, b) for a, b, k in zip(events[:-1], events[1:], keep) if k]


def normalise_strides(time, values, stride_list, n_points=N_POINTS):
    """Array (n_strides, n_points); strides with missing samples are left out."""
    time = np.asarray(time, dtype=float)
    values = np.asarray(values, dtype=float)
    curves = []
    for start, end in stride_list:
        if start < time[0] or end > time[-1]:
            continue
        inside = (time >= start) & (time <= end)
        if inside.sum() < 10 or not np.isfinite(values[inside]).all():
            continue
        curves.append(np.interp(np.linspace(start, end, n_points), time, values))
    return np.array(curves).reshape(-1, n_points)
