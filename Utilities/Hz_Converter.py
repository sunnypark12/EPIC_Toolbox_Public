"""Downsample a CSV (for example EMG from 2000 Hz to 200 Hz) with an anti-alias filter.

    python Utilities/Hz_Converter.py emg_2000Hz.csv -o emg_200Hz.csv --from-rate 2000 --to-rate 200

Raw EMG holds most of its signal between 20 and 450 Hz, so at 200 Hz much of it is
gone. For EMG amplitude, compute the envelope first and downsample that.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from scipy.signal import decimate

from EPIC_Core.Signals import sampling_rate
from Utilities.Common import add_output_arguments, check_output, save_csv


def downsample(df, from_rate, to_rate):
    """Zero-phase decimation of every column except time; gaps (NaN) stay gaps."""
    factor = int(round(from_rate / to_rate))
    if from_rate <= 1.01 * to_rate:
        raise ValueError(f"The file is already at {from_rate:g} Hz; choose a --to-rate below that")
    if factor < 2 or abs(from_rate / to_rate - factor) > 0.01 * factor:
        raise ValueError(f"{from_rate:g} Hz is not a whole multiple of {to_rate:g} Hz")
    out = {}
    for column in df.columns:
        values = df[column].to_numpy(dtype=float)
        if column.lower() == "time":
            out[column] = values[::factor]
            continue
        valid = np.isfinite(values)
        if not valid.any():
            out[column] = values[::factor]
            continue
        rows = np.arange(len(values))
        filled = np.interp(rows, rows[valid], values[valid])
        out[column] = np.where(valid[::factor], decimate(filled, factor, zero_phase=True), np.nan)
    return pd.DataFrame(out)


def main():
    parser = argparse.ArgumentParser(description="Downsample a CSV with an anti-alias filter.")
    parser.add_argument("input", help="CSV file to downsample")
    add_output_arguments(parser, required=True)
    parser.add_argument("--from-rate", type=float, help="input rate in Hz (default: from the time column)")
    parser.add_argument("--to-rate", type=float, default=200.0, help="output rate in Hz (default: 200)")
    args = parser.parse_args()

    output = check_output(args.output, args.overwrite, [args.input])
    df = pd.read_csv(args.input)
    time = next((c for c in df.columns if c.lower() == "time"), None)
    if args.from_rate is None and time is None:
        raise SystemExit("The file has no time column, so give its rate with --from-rate")
    rate = args.from_rate or sampling_rate(df[time])
    try:
        result = downsample(df, rate, args.to_rate)
    except ValueError as error:
        raise SystemExit(str(error))
    print(f"{rate:g} Hz -> {args.to_rate:g} Hz")
    save_csv(result, output)


if __name__ == "__main__":
    main()
