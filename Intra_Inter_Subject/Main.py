"""
Average strides across people or across tasks, split into paretic and non-paretic limbs.

    python Intra_Inter_Subject/Main.py --mode inter --subjects ST01 ST20 --task normal_walk_1_0-3 --sensor moment
    python Intra_Inter_Subject/Main.py --mode intra --subject ST04 --sensor angle

Run_Analysis.py asks for the same choices interactively.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt

from EPIC_Core import Plotting
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, list_subjects, list_tasks, output_path,
)
from Intra_Inter_Subject.Analysis import inter_subject, intra_subject
from Intra_Inter_Subject.Task_Groups import expand_task_groups
from Intra_Inter_Subject.Visualization import plot_average

SENSORS = ["angle", "velocity", "moment", "power", "grf", "insole", "imu", "emg"]


def subject_range(first, last, root=None):
    """Available subjects from first to last, e.g. ST01 to ST20."""
    names = [re.fullmatch(r"(ST|AB)(\d+)", name) for name in (first, last)]
    if not all(names) or names[0][1] != names[1][1]:
        raise ValueError("subjects must be two names like ST01 ST20 or AB01 AB05")
    prefix = names[0][1]
    low, high = sorted(int(name[2]) for name in names)
    return [s for s in list_subjects(root, prefix) if low <= int(s[2:]) <= high]


def run(mode, sensor, root=None, subjects=None, task=None, tasks=None, show=True):
    """Run one analysis and save its figure. `subjects` is a list (one name for intra)."""
    if mode == "inter":
        groups, messages = inter_subject(subjects, task, sensor, root)
        title, counted = f"{task}: {sensor}, mean across subjects", "subjects"
        name = f"inter_{task}_{sensor}.png"
    else:
        subject = subjects[0]
        chosen = expand_task_groups(tasks) if tasks else list_tasks(subject, root)
        groups, messages = intra_subject(subject, chosen, sensor, root)
        title, counted = f"{subject}: {sensor}, mean across tasks", "tasks"
        name = f"intra_{subject}_{sensor}.png"
    for message in messages:
        print(f"Data note: {message}")
    Plotting.start(not show)
    Plotting.save(plot_average(groups, title, counted), output_path("averages", name))
    if show:
        plt.show()


def main():
    parser = argparse.ArgumentParser(description="Average strides across people or tasks")
    parser.add_argument("--mode", choices=["inter", "intra"], required=True)
    parser.add_argument("--sensor", choices=SENSORS, default="angle")
    parser.add_argument("--subjects", nargs=2, metavar=("FIRST", "LAST"), help="inter: subject range")
    parser.add_argument("--task", help="inter: task name")
    parser.add_argument("--subject", help="intra: subject")
    parser.add_argument("--tasks", nargs="+", help="intra: tasks or task groups (default: all)")
    parser.add_argument("--no-show", action="store_true")
    add_data_root_argument(parser)
    args = parser.parse_args()
    if args.mode == "inter" and not (args.subjects and args.task):
        parser.error("--mode inter needs --subjects and --task")
    if args.mode == "intra" and not args.subject:
        parser.error("--mode intra needs --subject")
    try:
        subjects = (subject_range(*args.subjects, args.data_root) if args.mode == "inter"
                    else [args.subject])
        run(args.mode, args.sensor, args.data_root, subjects, args.task, args.tasks,
            not args.no_show)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
