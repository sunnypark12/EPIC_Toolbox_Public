"""
Scale each column (except time) to the range 0 to 1.

Author: Sunho Park
"""

from .Segment import time_name


def normalize(trial_data):
    """Min-max scale every column except time. Constant columns become 0."""
    result = trial_data.copy()
    columns = trial_data.columns.drop(time_name(trial_data))
    values = trial_data[columns].astype(float)
    span = values.max() - values.min()
    result[columns] = (values - values.min()) / span.where(span != 0, 1)
    return result
