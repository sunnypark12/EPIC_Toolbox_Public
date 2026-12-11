"""
Find time intervals where a condition is met in trial data.

Author: Sunho Park
"""

import numpy as np

from .Segment import time_name


def findTimes(condition_func, trial_data):
    """
    (first, last) time of every stretch of rows where the condition holds.

    condition_func takes the DataFrame and returns one boolean per row.
    """
    condition = np.asarray(condition_func(trial_data)).astype(int)
    edges = np.flatnonzero(np.diff(np.r_[0, condition, 0]))
    time = trial_data[time_name(trial_data)].to_numpy()
    return [(time[start], time[stop - 1]) for start, stop in zip(edges[::2], edges[1::2])]
