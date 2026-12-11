"""
Run every tool in the toolbox on synthetic data and report which ones work.

    python Examples/Run_All.py            # saves figures without opening windows
    python Examples/Run_All.py --show     # opens each window; close it to continue

To test the tools on a real subject instead, with the single-person tools:

    python Examples/Run_All.py --subject ST01 --task normal_walk_1_1-2 --show

There, "NEEDS DATA" means that the tool works but the subject lacks something it needs.
The data folder is only read. Results are in Outputs/. The same list of commands is run by the automatic tests.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from EPIC_Core.Data import MissingDataError, add_data_root_argument, list_tasks, trial_file
from Make_Synthetic_Data import ABLE_BODIED, STANDING, STROKE, TASK, build

ROOT = Path(__file__).resolve().parents[1]
OPENED = "Opening the window"
INTERACTIVE = "Intra_Inter_Subject/Run_Analysis.py"


def commands(data, out):
    """(script and arguments, text its output must contain, opens a window) for every tool."""
    mat = data / "gait_mat"
    healthy = sorted((mat / "healthy").iterdir())
    root = ["--data-root", data]
    st = ["--subject", STROKE, "--task", TASK, *root]
    ab = ["--subject", ABLE_BODIED[0], "--task", TASK, *root]
    biomechanics, power = "Analysis_Modules/Biomechanics", "Analysis_Modules/Joint_Power"
    extraction = "Data_Processing_Pipeline/Extraction"
    items = [
        ([INTERACTIVE], "Saved", True),
        (["Check_Data.py", *root], "sync ok", False),
        (["Visualization/Comparison.py", "--task", TASK, *root], "Saved", True),
        (["Visualization/Gait_Visualization_3D.py", *st], "Saved", True),
        ([f"{biomechanics}/GDI_Calculator.py", *st], "  paretic: ", False),
        ([f"{biomechanics}/Modified_GDI.py", *st], "  paretic: ", False),
        ([f"{biomechanics}/Modified_MGS_AB.py", "--subject-file", mat / "patient",
          "--reference-files", *healthy], "Saved", True),
        (["Analysis_Modules/Fall_Risk/Fall_Risk_Assessment.py", "--subject", STROKE, *root,
          "--standing-task", STANDING, "--walkway-file", mat / "patient",
          "--walkway-reference", *healthy], "flagged of 4 assessed", False),
        ([f"{power}/Power_ST.py", *st], "Saved", True),
        ([f"{power}/Power_AB.py", *ab], "Saved", True),
        ([f"{power}/Joint_Work.py", *st], "Saved", True),
        (["Intra_Inter_Subject/Main.py", "--mode", "inter", "--subjects", ABLE_BODIED[0],
          ABLE_BODIED[-1], "--task", TASK, "--sensor", "moment", *root], "Saved", True),
        (["Intra_Inter_Subject/Main.py", "--mode", "intra", "--subject", STROKE,
          "--tasks", "normal_walk", "--sensor", "imu", *root], "Saved", True),
        (["Plot_Stroke/Plot_Moment.py", *st], "Saved", True),
        (["Data_Processing_Pipeline/Topics/Main.py", *st], "Saved", True),
        ([f"{extraction}/ID_Feature_Extractor.py", *st], "Saved", False),
        ([f"{extraction}/Average_Gait_Data.py", *sorted((mat / "patient").iterdir()),
          "-o", out / "patient_gait_mat.csv", "--overwrite"], "Saved", False),
        ([f"{extraction}/Gait_Mat_Feature_Extractor.py", mat / "patient"], "Cadence", False),
        (["Utilities/STO_to_CSV.py", data / "converters/trial.sto",
          "-o", out / "trial_moment.csv", "--overwrite"], "Saved", False),
        (["Utilities/Hz_Converter.py", data / STROKE / TASK / f"{STROKE}_{TASK}_emg.csv",
          "-o", out / "emg_200Hz.csv", "--overwrite"], "2000 Hz -> 200 Hz", False),
    ]
    for script in ("Plot_All_Sensors", "Plot_Individual_Sensor", "Plot_Individual_Sensor_Animated"):
        items.append(([f"Plot_Stroke/{script}.py", *st], "Saved", True))
        items.append(([f"Plot_AbleBodied/{script}.py", *ab], "Saved", True))
    if (data / "converters/trial.c3d").exists():
        items.append((["Utilities/C3D_Converter.py", data / "converters/trial.c3d",
                       "-o", out / "c3d_emg.csv", "--overwrite"], "Saved", False))
    return items


def subject_commands(subject, task, root, out):
    """The same for one real subject. Files are only written to `out` and Outputs/."""
    trial = ["--subject", subject, "--task", task, *root]
    stroke = subject.upper().startswith("ST")
    biomechanics, power = "Analysis_Modules/Biomechanics", "Analysis_Modules/Joint_Power"
    plots = "Plot_Stroke" if stroke else "Plot_AbleBodied"
    items = [(["Check_Data.py", "--subjects", subject, *root], subject, False)]
    for script in ("Plot_All_Sensors", "Plot_Individual_Sensor", "Plot_Individual_Sensor_Animated"):
        items.append(([f"{plots}/{script}.py", *trial], "Saved", True))
    if stroke:
        items += [
            (["Plot_Stroke/Plot_Moment.py", *trial], "Saved", True),
            ([f"{biomechanics}/GDI_Calculator.py", *trial], "paretic: ", False),
            ([f"{biomechanics}/Modified_GDI.py", *trial], "paretic: ", False),
            (["Analysis_Modules/Fall_Risk/Fall_Risk_Assessment.py", "--subject", subject, *root],
             "assessed", False),
        ]
    items += [
        ([f"{power}/{'Power_ST' if stroke else 'Power_AB'}.py", *trial], "Saved", True),
        ([f"{power}/Joint_Work.py", *trial], "Saved", True),
        (["Visualization/Gait_Visualization_3D.py", *trial], "Saved", True),
        (["Visualization/Comparison.py", "--task", task, *root], "Saved", True),
        (["Intra_Inter_Subject/Main.py", "--mode", "intra", "--subject", subject,
          "--tasks", task, "--sensor", "angle", *root], "Saved", True),
        (["Data_Processing_Pipeline/Topics/Main.py", *trial], "Saved", True),
        (["Data_Processing_Pipeline/Extraction/ID_Feature_Extractor.py", *trial], "Saved", False),
    ]
    emg = trial_file(subject, task, "emg", root[1] if root else None)
    if emg:
        items.append((["Utilities/Hz_Converter.py", emg, "-o", out / f"{subject}_{task}_emg_100Hz.csv",
                       "--to-rate", 100, "--overwrite"], "-> 100 Hz", False))
    return items


def run(arguments, expected, has_window, data, show=False):
    """Run one tool. Returns (whether it worked, its output)."""
    answers = f"{data}\n2\n{STROKE}\n{TASK}\nangle\n" if arguments == [INTERACTIVE] else ""
    arguments = [str(a) for a in arguments]
    environment = os.environ | {"PYTHONIOENCODING": "utf-8"}
    if has_window and not show:
        arguments.append("--no-show")
        environment["MPLBACKEND"] = "Agg"
    done = subprocess.run([sys.executable, *arguments], cwd=ROOT, env=environment, input=answers,
                          capture_output=True, text=True, encoding="utf-8")
    output = done.stdout + done.stderr
    # The plot window saves nothing until someone presses a Save button.
    done_its_job = expected in output or (show and has_window and OPENED in output)
    return done.returncode == 0 and done_its_job and "Traceback" not in output, output


def main():
    parser = argparse.ArgumentParser(description="Run every tool on synthetic data")
    parser.add_argument("--show", action="store_true", help="open each window; close it to continue")
    parser.add_argument("--subject", help="test on this real subject instead, such as ST01")
    parser.add_argument("--task", help="its task, such as normal_walk_1_1-2")
    add_data_root_argument(parser)
    args = parser.parse_args()
    show, out = args.show, ROOT / "Outputs" / "converted"
    if bool(args.subject) != bool(args.task):
        parser.error("--subject and --task go together")
    if args.data_root and not args.subject:
        parser.error("--data-root needs --subject and --task")
    if args.subject:
        try:
            if args.task not in list_tasks(args.subject, args.data_root):
                sys.exit(f"{args.subject} has no task {args.task}. "
                         f"It has: {', '.join(list_tasks(args.subject, args.data_root))}")
        except MissingDataError as error:
            sys.exit(f"Needs additional data: {error}")
        data = Path(args.data_root).resolve() if args.data_root else None
        items = subject_commands(args.subject, args.task, ["--data-root", data] if data else [], out)
    else:
        data = build(ROOT / "Synthetic_Data")
        items = commands(data, out)
    failed = lacking = 0
    for arguments, expected, has_window in items:
        worked, output = run(arguments, expected, has_window, data, show)
        if args.subject and "needs additional data" in output.lower() and "Traceback" not in output and not worked:
            lacking += 1
            print("NEEDS DATA", arguments[0], flush=True)
            print(*(f"    {line}" for line in output.splitlines() if line.strip()), sep="\n")
            continue
        print("PASS" if worked else "FAIL", arguments[0], flush=True)
        if not worked:
            failed += 1
            print(output or "    It stopped without a message; Python itself may have crashed.")
    if not args.subject and not (data / "converters/trial.c3d").exists():
        print("SKIP Utilities/C3D_Converter.py (pip install ezc3d to test it)")
    print(f"\n{len(items) - failed - lacking} of {len(items)} tools work"
          + (f", {lacking} need additional data" if lacking else "") + f". Figures and tables are in {ROOT / 'Outputs'}")
    sys.exit(failed > 0)


if __name__ == "__main__":
    main()
