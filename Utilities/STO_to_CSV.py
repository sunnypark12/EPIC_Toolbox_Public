"""Convert an OpenSim .sto or .mot file to CSV.

    python Utilities/STO_to_CSV.py trial_ID.sto -o trial_moment.csv
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Data_Processing_Pipeline.Processing.Data_Loader import DataLoader
from Utilities.Common import add_output_arguments, check_output, save_csv


def main():
    parser = argparse.ArgumentParser(description="Convert an OpenSim .sto or .mot file to CSV.")
    parser.add_argument("input", help=".sto or .mot file")
    add_output_arguments(parser, required=True)
    args = parser.parse_args()

    output = check_output(args.output, args.overwrite, [args.input])
    try:
        df = DataLoader.load_sto(args.input)
    except (FileNotFoundError, ValueError) as error:
        raise SystemExit(str(error))
    save_csv(df, output)


if __name__ == "__main__":
    main()
