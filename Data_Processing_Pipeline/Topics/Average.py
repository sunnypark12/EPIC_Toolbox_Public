"""
Compute average, std, max, and min across multiple trials or gait cycles.

Author: Sunho Park
"""

import numpy as np


def average(trials_array, topics_list=None):
    """
    Sample-by-sample mean, std, max and min across trials for each column.

    Row i of every trial must mean the same moment, so put trials on a common base
    first (for example EPIC_Core.Gait.normalise_strides for gait cycles).

    Returns four dictionaries, (mean, std, max, min), keyed by column name.
    """
    if len({len(trial) for trial in trials_array}) > 1:
        raise ValueError("Trials have different lengths; time-normalise them first")
    if topics_list is None:
        topics_list = list(trials_array[0].columns)

    results = ({}, {}, {}, {})
    for topic in topics_list:
        values = [trial[topic].to_numpy() for trial in trials_array if topic in trial]
        if not values:
            continue
        for result, function in zip(results, (np.nanmean, np.nanstd, np.nanmax, np.nanmin)):
            result[topic] = function(np.stack(values), axis=0)
    return results
