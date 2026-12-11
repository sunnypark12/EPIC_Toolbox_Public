"""Extract the EMG (or any other analog) channels of a C3D file to CSV.

    python Utilities/C3D_Converter.py trial.c3d -o emg.csv
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

from Utilities.Common import add_output_arguments, check_output, save_csv


def main():
    parser = argparse.ArgumentParser(description="Extract analog channels from a C3D file.")
    parser.add_argument("input", help="C3D file")
    parser.add_argument("--match", default="EMG", help="keep channels whose label contains this (default: EMG)")
    add_output_arguments(parser, required=True)
    args = parser.parse_args()

    try:
        import ezc3d
    except ImportError:
        raise SystemExit("Reading C3D files needs the ezc3d package: pip install ezc3d")

    output = check_output(args.output, args.overwrite, [args.input])
    if not Path(args.input).is_file():
        raise SystemExit(f"File not found: {args.input}")
    c3d = ezc3d.c3d(args.input)
    labels = c3d["parameters"]["ANALOG"]["LABELS"]["value"]
    rate = c3d["parameters"]["ANALOG"]["RATE"]["value"][0]
    analogs = c3d["data"]["analogs"][0]  # channels x samples
    keep = [i for i, label in enumerate(labels) if args.match.lower() in label.lower()]
    if not keep:
        raise SystemExit(f"No analog channel contains '{args.match}'. Channels: {', '.join(labels)}")

    # Delsys labels look like 'Sensor 3.EMG3'; keep the part after the dot.
    names = [labels[i].split(".")[-1] for i in keep]
    if len(set(names)) < len(names):
        names = [labels[i] for i in keep]
    df = pd.DataFrame(analogs[keep].T, columns=names)
    df.insert(0, "time", np.arange(len(df)) / rate)
    print(f"{len(keep)} channels at {rate:g} Hz")
    save_csv(df, output)


if __name__ == "__main__":
    main()
