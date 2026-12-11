"""
Put OpenSim results and sensor data on one time base and merge gait cycles.

Author: Sunho Park
"""

import numpy as np
import pandas as pd


class TrialConsolidator:
    """Merge two tables of the same trial that have different sampling rates.

    Both must already share a clock. Some IMU and insole exports do not; pass those
    through EPIC_Core.Sync.align_wearable first.
    """

    def __init__(self, sensor_data, sto_data):
        self.sensor_data = sensor_data
        self.sto_data = sto_data

    def align_data(self, time_column="time"):
        """Interpolate sto_data at the sensor times; NaN where sto_data has no samples."""
        for data in (self.sensor_data, self.sto_data):
            if time_column not in data.columns:
                raise KeyError(f"Missing '{time_column}' in one or both datasets.")
        merged = self.sensor_data.reset_index(drop=True)
        aligned = {
            col: np.interp(merged[time_column], self.sto_data[time_column], self.sto_data[col],
                           left=np.nan, right=np.nan)
            for col in self.sto_data.columns if col != time_column
        }
        return pd.concat([merged, pd.DataFrame(aligned)], axis=1)

    @staticmethod
    def merge_gait_cycles(gait_cycles):
        """Stack segmented cycles into one table with a 'Cycle' number column."""
        numbered = [c.assign(Cycle=i) for i, c in enumerate(gait_cycles, start=1)]
        return pd.concat(numbered, ignore_index=True)
