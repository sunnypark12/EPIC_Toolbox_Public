"""Interactive version of Main.py: python Intra_Inter_Subject/Run_Analysis.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from EPIC_Core.Data import MissingDataError, list_subjects, list_tasks
from Intra_Inter_Subject.Main import SENSORS, run, subject_range
from Intra_Inter_Subject.Task_Groups import get_available_task_groups


def ask(question, default=None):
    answer = input(f"{question}{f' [{default}]' if default else ''}: ").strip()
    return answer or default


def main():
    try:
        root = ask("Data folder (Enter for the default)")
        print("Subjects:", ", ".join(list_subjects(root)))
        mode = "inter" if ask("1 = average across people, 2 = across one person's tasks", "1") == "1" else "intra"
        task = tasks = None
        if mode == "inter":
            first = ask("First subject", "ST01").upper()
            subjects = subject_range(first, ask("Last subject", first).upper(), root)
            print("Selected:", ", ".join(subjects) or "none")
            print("Tasks:", ", ".join(sorted({t for s in subjects for t in list_tasks(s, root)})))
            task = ask("Task", "normal_walk_1_0-3")
        else:
            subjects = [ask("Subject", "ST04").upper()]
            available = list_tasks(subjects[0], root)
            print("Tasks:", ", ".join(available))
            print("Groups:", ", ".join(get_available_task_groups(available)))
            chosen = ask("Tasks or groups, separated by commas (Enter for all)")
            tasks = [t.strip() for t in chosen.split(",")] if chosen else None
        sensor = ask(f"Signal ({', '.join(SENSORS)})", "angle")
        if sensor not in SENSORS:
            print(f"Unknown signal: {sensor}")
            return
        run(mode, sensor, root, subjects, task, tasks)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
    except (ValueError, EOFError):
        print("Input not understood. Subjects look like ST04 or AB02.")


if __name__ == "__main__":
    main()
