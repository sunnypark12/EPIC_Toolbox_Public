"""
Extract one person's temporal, spatial, symmetry and variability parameters from gait
mat data: a folder of PKMAS .txt exports, one export, or an averaged CSV.

    python Data_Processing_Pipeline/Extraction/Gait_Mat_Feature_Extractor.py GaitMatData/patient

Author: Sunho Park
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd

from Data_Processing_Pipeline.Extraction.Average_Gait_Data import average_files


def read_walkway(path):
    """Summary table of one person; several exports are averaged."""
    path = Path(path)
    if path.is_dir():
        exports = sorted(p for p in path.glob("*.txt") if not p.name.startswith("."))
        if not exports:
            raise ValueError(f"No PKMAS .txt exports in {path}")
        return average_files(exports)
    if path.suffix.lower() == ".txt":
        return average_files([path])
    return pd.read_csv(path)


class GaitMatFeatureExtractor:
    """Gait parameters of one person, from any input read_walkway accepts."""

    def __init__(self, gaitmat_data_path):
        self.data = read_walkway(gaitmat_data_path)

    def _row(self, statistic, side=None):
        """One summary row; side is 'Left', 'Right' or None for both feet together."""
        sides = self.data.iloc[:, 1].fillna("").str.strip()
        wanted = (self.data.iloc[:, 0] == statistic) & (sides == side if side else ~sides.isin(["Left", "Right"]))
        if not wanted.any():
            raise ValueError(f"Gait mat file has no '{statistic}' {side or ''} row")
        return self.data[wanted].iloc[0]

    def get_temporal_parameters(self):
        """Extract temporal parameters from gait mat data."""
        mean = self._row('Mean')
        return {
            'Cadence (steps/min)': float(mean['Cadence (steps/min.)']),
            'Step Time (sec)': float(mean['Step Time (sec.)']),
            'Stride Time (sec)': float(mean['Stride Time (sec.)']),
            'Stance Time (sec)': float(mean['Stance Time (sec.)']),
            'Swing Time (sec)': float(mean['Swing Time (sec.)']),
            'Single Support Time (sec)': float(mean['Single Support (sec.)']),
            'Double Support Time (sec)': float(mean['Total D. Support (sec.)']),
            'Stance %': float(mean['Stance %']),
            'Swing %': float(mean['Swing %']),
            'Single Support %': float(mean['Single Support %']),
            'Double Support %': float(mean['Total D. Support %'])
        }

    def get_spatial_parameters(self):
        """Extract spatial parameters from gait mat data."""
        mean = self._row('Mean')
        return {
            'Step Length (cm)': float(mean['Step Length (cm.)']),
            'Stride Length (cm)': float(mean['Stride Length (cm.)']),
            'Stride Width (cm)': float(mean['Stride Width (cm.)']),
            'Foot Length (cm)': float(mean['Foot Length (cm.)']),
            'Foot Width (cm)': float(mean['Foot Width (cm.)']),
            'Foot Area (cm²)': float(mean['Foot Area (cm. x cm.)']),
            'Toe In/Out Angle (degrees)': float(mean['Toe In/Out Angle (degrees)']),
            'Walking Speed (cm/sec)': float(mean['Velocity (cm./sec.)'])
        }

    def get_symmetry_parameters(self):
        """Left/right ratios, and the left and right means behind them."""
        left, right, ratio = self._row('Mean', 'Left'), self._row('Mean', 'Right'), self._row('Ratio')
        return {
            'Step Length Symmetry': float(ratio['Step Length (cm.)']),
            'Step Time Symmetry': float(ratio['Step Time (sec.)']),
            'Stance Time Symmetry': float(ratio['Stance Time (sec.)']),
            'Swing Time Symmetry': float(ratio['Swing Time (sec.)']),
            'Left Step Length (cm)': float(left['Step Length (cm.)']),
            'Right Step Length (cm)': float(right['Step Length (cm.)']),
            'Left Stance Time (sec)': float(left['Stance Time (sec.)']),
            'Right Stance Time (sec)': float(right['Stance Time (sec.)'])
        }

    def get_variability_parameters(self):
        """Extract variability parameters (SD) from gait mat data."""
        sd = self._row('S.D.')
        return {
            'Step Length SD (cm)': float(sd['Step Length (cm.)']),
            'Step Time SD (sec)': float(sd['Step Time (sec.)']),
            'Stride Length SD (cm)': float(sd['Stride Length (cm.)']),
            'Stride Width SD (cm)': float(sd['Stride Width (cm.)']),
            'Stance Time SD (sec)': float(sd['Stance Time (sec.)']),
            'Swing Time SD (sec)': float(sd['Swing Time (sec.)'])
        }

    def get_all_parameters(self):
        """Get all gait parameters (temporal, spatial, symmetry, variability)."""
        return {
            **self.get_temporal_parameters(),
            **self.get_spatial_parameters(),
            **self.get_symmetry_parameters(),
            **self.get_variability_parameters(),
        }


def main():
    parser = argparse.ArgumentParser(description="Print one person's gait mat parameters.")
    parser.add_argument("input", help="folder of PKMAS .txt exports, one export, or an averaged CSV")
    args = parser.parse_args()
    try:
        parameters = GaitMatFeatureExtractor(args.input).get_all_parameters()
    except KeyError as error:
        raise SystemExit(f"Gait mat file has no column {error}")
    except (FileNotFoundError, ValueError) as error:
        raise SystemExit(str(error))
    for name, value in parameters.items():
        print(f"{name:30s} {value:8.3f}")


if __name__ == "__main__":
    main()
