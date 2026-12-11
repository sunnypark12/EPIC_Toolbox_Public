"""
Join channels from different topics (signals) into a single table.

Author: Sunho Park
"""

import pandas as pd


def consolidate(trial_data, topics_list=None, short_names=False, prepend=True):
    """
    Put the tables of several topics side by side.

    Parameters
    ----------
    trial_data : dict of pd.DataFrame, or pd.DataFrame
        Topics by name, all sampled at the same times
    topics_list : list of str, optional
        Topics to join; all by default, missing ones are skipped
    short_names : bool
        Name columns F1, F2, ... instead of their long names
    prepend : bool
        Put the topic name in front of its column names

    Returns
    -------
    tuple
        (joined table, table of short and long names)
    """
    topics = [t for t in (topics_list or list(trial_data.keys())) if t in trial_data]
    if not topics:
        raise ValueError("None of the requested topics are in the trial")

    tables, long_names = [], []
    for topic in topics:
        table = trial_data[topic]
        if isinstance(table, pd.Series):
            long_names.append(topic)
            table = table.to_frame()
        else:
            long_names.extend(f"{topic}_{c}" if prepend else c for c in table.columns)
        tables.append(table.reset_index(drop=True))
    if len({len(table) for table in tables}) > 1:
        raise ValueError("Topics have different numbers of rows; resample them to one rate first")

    joined = pd.concat(tables, axis=1)
    names = [f"F{i}" for i in range(1, len(long_names) + 1)]
    joined.columns = names if short_names else long_names
    return joined, pd.DataFrame({"ShortName": names, "LongName": long_names})
