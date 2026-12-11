"""
Cut data between two specified time points.

Author: Sunho Park
"""

from .Segment import time_name


def cut(trial_data, start_time, end_time):
    """Rows between start_time and end_time (seconds, both included)."""
    return trial_data[trial_data[time_name(trial_data)].between(start_time, end_time)]
