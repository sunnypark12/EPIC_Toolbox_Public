"""
Multifeature gait score (MGS) from walkway (GaitMat) files.

Compares one person with able-bodied people on timing, amplitude, variability and
symmetry. Walkway data is not part of the dataset: use your own. Give one item per
person: a folder with their PKMAS .txt exports, a single export, or an averaged CSV.

    python Analysis_Modules/Biomechanics/Modified_MGS_AB.py --subject-file patient \
        --reference-files healthy/person1 healthy/person2 healthy/person3 ...

Without able-bodied data it still lists the person's measurements.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib.pyplot as plt
import numpy as np

from Data_Processing_Pipeline.Extraction.Gait_Mat_Feature_Extractor import GaitMatFeatureExtractor
from EPIC_Core import Plotting
from EPIC_Core.Data import output_path
from EPIC_Core.Scores import MGS_ASPECTS, multifeature_gait_score


def plot_scores(result):
    """Radar plot of the four partial scores."""
    names, scores = list(result.details), list(result.details.values())
    angles = np.linspace(0, 2 * np.pi, len(names), endpoint=False)
    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw={"polar": True})
    ax.fill(angles, scores, color=Plotting.LEFT, alpha=0.25)
    ax.plot(np.r_[angles, angles[0]], scores + scores[:1], color=Plotting.LEFT, marker="o")
    ax.set_xticks(angles, names)
    ax.set_ylim(0, 10)
    ax.set_title(f"Multifeature gait score: {result.value:.1f}/10", pad=20)
    fig.tight_layout()
    return fig


def main():
    parser = argparse.ArgumentParser(description="Multifeature gait score")
    parser.add_argument("--subject-file", required=True,
                        help="this person's gait mat exports (folder, .txt or averaged .csv)")
    parser.add_argument("--reference-files", nargs="*", default=[],
                        help="the same for able-bodied people, one item per person")
    parser.add_argument("--no-show", action="store_true")
    args = parser.parse_args()
    Plotting.start(args.no_show)

    absent = [f for f in [args.subject_file, *args.reference_files] if not Path(f).exists()]
    if absent:
        print(f"Needs additional data: file not found: {', '.join(absent)}")
        return
    people = []
    for path in [args.subject_file, *args.reference_files]:
        try:
            people.append(GaitMatFeatureExtractor(path).get_all_parameters())
        except KeyError as error:
            print(f"Needs additional data: {path} has no column {error}")
            return
        except ValueError as error:
            print(f"Needs additional data: {path}: {error}")
            return
    patient, *reference = people
    print(f"Person: {args.subject_file}")
    print(f"Able-bodied group: {len(reference)} people")
    for path in args.reference_files:
        print(f"  {path}")
    print("\nMeasurements (symmetry is left / right)")
    for aspect, names in MGS_ASPECTS.items():
        for name in names:
            mean = f"   able-bodied mean {np.mean([r[name] for r in reference]):8.2f}" if reference else ""
            print(f"  {aspect:12s}{name:28s}{patient[name]:8.2f}{mean}")
    print()
    result = multifeature_gait_score(patient, reference)
    print(result)
    if result.value is not None:
        path = output_path("scores", f"mgs_{Path(args.subject_file).stem}.png")
        Plotting.save(plot_scores(result), path)
        if not args.no_show:
            plt.show()


if __name__ == "__main__":
    main()
