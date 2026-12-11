"""
Retrieve available channel names for a given topic in trial data.

Author: Sunho Park
"""

import pandas as pd


def channels(trial_data, topic):
    """Channel names of one topic, or [] if the trial does not have it."""
    if topic not in trial_data:
        return []
    data = trial_data[topic]
    return list(data.columns) if isinstance(data, pd.DataFrame) else [data.name]
