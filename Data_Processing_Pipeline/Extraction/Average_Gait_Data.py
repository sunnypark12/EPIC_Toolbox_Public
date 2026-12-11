"""
Average several PKMAS gait mat exports of the same participant and condition.

    python Data_Processing_Pipeline/Extraction/Average_Gait_Data.py t1.txt t2.txt t3.txt -o averaged.csv

Author: Sunho Park
"""

import argparse
import sys
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd

from Utilities.Common import add_output_arguments, check_output, save_csv


def read_gait_data(file_path):
    """Summary rows (#Samples ... %CV) of one PKMAS export.

    Only the table is read: the lines above it hold the participant name and test date.
    """
    with open(file_path, "rb") as f:
        encoding = "utf-16" if f.read(2) in (b"\xff\xfe", b"\xfe\xff") else "latin1"
    lines = Path(file_path).read_text(encoding=encoding).splitlines()
    header = next((i for i, line in enumerate(lines) if "First Contact (sec.)" in line), None)
    if header is None:
        raise ValueError(f"Not a PKMAS export: {file_path}")
    df = pd.read_csv(StringIO("\n".join(lines[header:])), sep="\t", dtype=str)
    labels = df.iloc[:, 0]
    if not (labels == "%CV").any():
        raise ValueError(f"No summary table in {file_path}")
    df = df.loc[:labels[labels == "%CV"].index[0]]
    values = df.iloc[:, 2:].apply(pd.to_numeric, errors="coerce")
    values.index = pd.MultiIndex.from_arrays([df.iloc[:, 0], df.iloc[:, 1].fillna("").str.strip()])
    return values


def average_files(paths):
    """Mean over files of every summary value, matched by row and column name."""
    tables = [read_gait_data(path) for path in paths]
    stacked = pd.concat(tables)
    mean = stacked.groupby(level=[0, 1], sort=False).mean().reset_index()
    mean.columns = ["", "", *mean.columns[2:]]
    return mean


def main():
    parser = argparse.ArgumentParser(description="Average PKMAS gait mat exports.")
    parser.add_argument("inputs", nargs="+", help="PKMAS .txt files")
    add_output_arguments(parser, required=True)
    args = parser.parse_args()
    output = check_output(args.output, args.overwrite, args.inputs)
    try:
        result = average_files(args.inputs)
    except (FileNotFoundError, ValueError) as error:
        raise SystemExit(str(error))
    save_csv(result, output)


if __name__ == "__main__":
    main()
