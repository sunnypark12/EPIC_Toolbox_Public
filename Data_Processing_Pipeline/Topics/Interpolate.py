"""
Resample a trial onto evenly spaced times.

Author: Sunho Park
"""

import numpy as np
import pandas as pd
from scipy import interpolate

from .Segment import time_name


def interpolate_data(trial_data, method='linear'):
    """Same number of samples on an even time grid ('linear', 'cubic', ...)."""
    name = time_name(trial_data)
    time = trial_data[name].to_numpy(dtype=float)
    new_time = np.linspace(time[0], time[-1], len(time))
    result = {name: new_time}
    for column in trial_data.columns.drop(name):
        result[column] = interpolate.interp1d(time, trial_data[column], kind=method)(new_time)
    return pd.DataFrame(result)
