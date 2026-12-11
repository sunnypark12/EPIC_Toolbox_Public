"""
Peak joint moments and mean moment curves over the gait cycle.

    python Data_Processing_Pipeline/Extraction/ID_Feature_Extractor.py --subject ST04 --task normal_walk_1_0-3

Author: Sunho Park
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd

from EPIC_Core import Gait
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, load_moments, load_signal, output_path,
)


class IDFeatureExtractor:
    """Features of sagittal hip, knee and ankle moments within detected strides."""

    JOINTS = ["hip_flexion", "knee_angle", "ankle_angle"]

    def __init__(self, moments, grf=None):
        """
        moments : table from EPIC_Core.Data.load_moments
        grf : force table used to find heel strikes; without it, or if a side is empty,
            strides are estimated from the hip abduction moment
        """
        self.moments = moments
        self.strides = {side: self._find_strides(grf, side) for side in "lr"}

    def _find_strides(self, grf, side):
        try:
            events = Gait.heel_strikes(grf, side) if grf is not None else []
        except MissingDataError:
            events = []
        if len(events) < 2:
            try:
                events = Gait.heel_strikes_from_moments(self.moments, side)
            except MissingDataError:
                events = []
        return Gait.strides(events)

    def compute_time_normalized_moments(self):
        """{column: array (strides, 101)} for every joint that has complete strides."""
        curves = {}
        for side, strides in self.strides.items():
            for joint in self.JOINTS:
                column = f"{joint}_{side}_moment"
                if column in self.moments:
                    values = Gait.normalise_strides(self.moments["time"], self.moments[column], strides)
                    if len(values):
                        curves[column] = values
        return curves

    def compute_peak_moments(self):
        """Highest and lowest moment of each stride, averaged over strides."""
        rows = [
            {
                "moment": column,
                "max_mean": curves.max(axis=1).mean(),
                "max_sd": curves.max(axis=1).std(ddof=1) if len(curves) > 1 else float("nan"),
                "min_mean": curves.min(axis=1).mean(),
                "min_sd": curves.min(axis=1).std(ddof=1) if len(curves) > 1 else float("nan"),
                "strides": len(curves),
            }
            for column, curves in self.compute_time_normalized_moments().items()
        ]
        if not rows:
            raise MissingDataError("a moment signal with at least one complete stride")
        return pd.DataFrame(rows).set_index("moment")


def main():
    parser = argparse.ArgumentParser(description="Peak joint moments per stride (N·m/kg).")
    parser.add_argument("--subject", required=True)
    parser.add_argument("--task", required=True)
    add_data_root_argument(parser)
    args = parser.parse_args()
    try:
        moments = load_moments(args.subject, args.task, args.data_root)
        try:
            grf = load_signal(args.subject, args.task, "grf", args.data_root)
        except MissingDataError:
            grf = None
        peaks = IDFeatureExtractor(moments, grf).compute_peak_moments()
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
        return
    print("Peak moments per stride, N·m/kg")
    print(peaks.round(3).to_string())
    path = output_path("pipeline", f"{args.subject}_{args.task}_peak_moments.csv")
    peaks.to_csv(path)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
