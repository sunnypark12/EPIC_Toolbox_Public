"""
Load OpenSim (.sto, .mot) and CSV files into DataFrames.

Author: Sunho Park
"""

import os

import pandas as pd


class DataLoader:
    """Load biomechanical data files. Use EPIC_Core.Data for trials in Processed_Data."""

    @staticmethod
    def load_file(file_path):
        """Load a .sto, .mot or .csv file based on its extension."""
        extension = os.path.splitext(file_path)[-1].lower()
        if extension in (".sto", ".mot"):
            return DataLoader.load_sto(file_path)
        if extension == ".csv":
            return DataLoader.load_csv(file_path)
        raise ValueError(f"Unsupported file format: {extension}")

    @staticmethod
    def load_csv(file_path):
        return pd.read_csv(file_path)

    @staticmethod
    def load_sto(file_path):
        """Load an OpenSim table: a header ending in 'endheader', then column names and data."""
        with open(file_path) as f:
            for number, line in enumerate(f, start=1):
                if "endheader" in line.lower():
                    break
            else:
                raise ValueError(f"No 'endheader' line, so not an OpenSim file: {file_path}")
        return pd.read_csv(file_path, skiprows=number, sep=r"\s+")
