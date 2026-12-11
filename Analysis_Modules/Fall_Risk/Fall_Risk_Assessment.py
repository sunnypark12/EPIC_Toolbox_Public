"""
Fall-risk indicators for one person.

Uses the participant file (Mini-BESTest, walking speed) and, when available, walkway
files and a quiet-standing trial. Anything that cannot be assessed is listed with the
data it needs.

    python Analysis_Modules/Fall_Risk/Fall_Risk_Assessment.py --subject ST04
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from Data_Processing_Pipeline.Extraction.Gait_Mat_Feature_Extractor import GaitMatFeatureExtractor
from EPIC_Core.Data import MissingDataError, add_data_root_argument, list_subjects
from EPIC_Core.Scores import fall_indicators


def main():
    parser = argparse.ArgumentParser(description="Fall-risk indicators")
    parser.add_argument("--subject", default="ST04")
    parser.add_argument("--standing-task", help="quiet-standing task name")
    parser.add_argument("--walkway-file", help="this person's gait mat exports (folder, .txt or averaged .csv)")
    parser.add_argument("--walkway-reference", nargs="*", default=[],
                        help="the same for able-bodied people, one item per person")
    parser.add_argument("--controls", nargs="+", help="able-bodied subjects (default: all AB*)")
    add_data_root_argument(parser)
    args = parser.parse_args()

    def walkway(path):
        if not Path(path).exists():
            raise MissingDataError(f"file not found: {path}")
        try:
            return GaitMatFeatureExtractor(path).get_all_parameters()
        except (KeyError, ValueError) as error:
            raise MissingDataError(f"gait mat data in {path}: {error}") from error

    try:
        print(fall_indicators(
            args.subject,
            controls=args.controls or list_subjects(args.data_root, "AB"),
            standing_task=args.standing_task,
            walkway=walkway(args.walkway_file) if args.walkway_file else None,
            walkway_reference=[walkway(f) for f in args.walkway_reference],
            root=args.data_root,
        ))
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
