"""
Split a trial into gait cycles at heel strikes found in the vertical ground reaction force.

Author: Sunho Park
"""

import matplotlib.pyplot as plt

from EPIC_Core import Gait


def time_name(df):
    """Name of the time column: 'time' or 'Time'."""
    for name in ("time", "Time"):
        if name in df.columns:
            return name
    raise ValueError(f"No time column found. Available columns: {list(df.columns)}")


def standardize_time_column(df):
    """Copy of the table with its time column named 'time'."""
    return df.rename(columns={time_name(df): "time"})


def get_gait_cycles_from_grf(grf, foot="left", force_threshold=50):
    """(start, end) times in seconds of each gait cycle of one foot.

    Raises MissingDataError if that foot has no vertical force. Cycles whose duration
    is far from the median (a missed or extra contact) are dropped.
    """
    sides = {"left": "l", "right": "r"}
    if foot not in sides:
        raise ValueError(f"foot must be 'left' or 'right', got {foot!r}")
    grf = standardize_time_column(grf)
    return Gait.strides(Gait.heel_strikes(grf, sides[foot], threshold=force_threshold))


def segment_gait_cycles(data, grf, foot="left", force_threshold=50):
    """
    Cut `data` into gait cycles of one foot.

    Cycles are cut by time, so `data` and `grf` may have different sampling rates, but
    they must share a clock (see EPIC_Core.Sync.align_wearable for IMU and insole data).

    Parameters
    ----------
    data : pd.DataFrame
        Table to segment, with a time column in seconds
    grf : pd.DataFrame
        Force table with LForceY_Vertical / RForceY_Vertical in newtons
    foot : str
        'left' or 'right'
    force_threshold : float
        Vertical force (N) that counts as ground contact

    Returns
    -------
    list of pd.DataFrame
        One table per cycle, with 'Gait_Percent' from 0 (heel strike) to 100 (next one)
    """
    data = standardize_time_column(data)
    time = data["time"]
    segments = []
    for start, end in get_gait_cycles_from_grf(grf, foot, force_threshold):
        if start < time.min() or end > time.max():
            continue
        segment = data[(time >= start) & (time <= end)].copy()
        segment["Gait_Percent"] = 100 * (segment["time"] - start) / (end - start)
        segments.append(segment)
    return segments


def plot_segmented_gait_cycles(segments, value_column, ylabel=None):
    """Overlay one column of every cycle on a 0-100 % axis and return the figure."""
    fig, ax = plt.subplots(figsize=(8, 5))
    for segment in segments:
        ax.plot(segment["Gait_Percent"], segment[value_column], color="#0072B2", alpha=0.35, lw=1)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Gait cycle (%)")
    ax.set_ylabel(ylabel or value_column)
    ax.set_title(f"{value_column}, {len(segments)} gait cycles")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig
