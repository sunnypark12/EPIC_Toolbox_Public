"""Run the command-line tools the way a user would, on the synthetic dataset."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from EPIC_Core.Data import subject_info
from Make_Synthetic_Data import TASK
from Run_All import commands
from Run_All import run as run_tool

ROOT = Path(__file__).resolve().parents[1]
MGS = "Analysis_Modules/Biomechanics/Modified_MGS_AB.py"


def run(*arguments):
    done = subprocess.run([sys.executable, *map(str, arguments)], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_every_tool_runs(synthetic, tmp_path):
    items = commands(synthetic, tmp_path)
    for arguments, expected, has_window in items:
        worked, output = run_tool(arguments, expected, has_window, synthetic)
        assert worked, f"{arguments}\n{output}"
    # A new script must be added to Run_All.py.
    scripts = {p.relative_to(ROOT).as_posix() for folder in (
        "Analysis_Modules", "Data_Processing_Pipeline", "Intra_Inter_Subject", "Plot_AbleBodied",
        "Plot_Stroke", "Utilities", "Visualization") for p in (ROOT / folder).rglob("*.py")
        if "__main__" in p.read_text(encoding="utf-8")}
    assert scripts - {a[0] for a, _, _ in items} <= {"Utilities/C3D_Converter.py"}


def test_missing_data_is_explained(synthetic):
    out = run("Visualization/Comparison.py", "--stroke", "ST99", "--able-bodied", "AB99",
              "--task", TASK, "--no-show", "--data-root", synthetic)
    assert "Needs additional data" in out


def test_no_private_paths():
    skipped = {"venv", ".venv", ".git", "Tests", "Outputs", "Synthetic_Data", "Processed_Data"}
    checked = 0
    for path in ROOT.rglob("*"):
        if path.suffix not in (".py", ".sh", ".md", ".txt") or skipped & set(path.relative_to(ROOT).parts):
            continue
        if path.parent.name == "GaitMatData":
            continue
        checked += 1
        assert "/Users/" not in path.read_text(encoding="utf-8"), path
    assert checked > 50


def test_file_names_are_spelled_exactly():
    """Macs ignore upper and lower case in file names; Linux does not."""
    exact = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
             if p.suffix in (".py", ".sh") and not {"venv", ".venv"} & set(p.relative_to(ROOT).parts)}
    names = {Path(p).name for p in exact}
    for path in [*ROOT.glob("*.md"), ROOT / "Intra_Inter_Subject/README.md", *ROOT.glob("Clinician_Distribution/**/*.*"),
                 *(ROOT / p for p in exact if p.startswith(("Examples", "Plot", "Analysis", "Utilities")))]:
        for found in re.findall(r"\w[\w/]*\.(?:py|sh)\b", path.read_text(encoding="utf-8")):
            folder = found.split("/")[0]
            correct = found in exact if "/" in found and (ROOT / folder).is_dir() else Path(found).name in names
            assert correct, f"{path.name} mentions {found}"


# Placeholders, not participant values. Any plausible number works; the side is simply the
# limb that has force data in these trials, not the person's paretic side.
PLACEHOLDER_MASS_KG = 70.0
PLACEHOLDER_MINIBEST = 20
PLACEHOLDER_SIDE = "L"


def test_published_layout(real, tmp_path):
    """ST01's real files stand in for AB01-AB05, with the paper's Table 1 headings."""
    from EPIC_Core.Scores import gait_deviation
    from Visualization.Comparison import compare_groups

    task = "normal_walk_1_0-6"
    sources = ["normal_walk_1_0-3", task, "normal_walk_1_0-9", "incline_walk_1_up5", "walk_backward_1_0-3"]
    controls = [f"AB0{i}" for i in range(1, 6)]
    for name, source in [*zip(controls, sources), ("ST01", "normal_walk_1_shuffle")]:
        folder = tmp_path / name / task
        folder.mkdir(parents=True)
        for signal in ("angle", "moment", "grf", "imu"):
            shutil.copy(real / "ST01" / source / f"ST01_{source}_{signal}.csv",
                        folder / f"{name}_{task}_{signal}.csv")
    (tmp_path / "participants.csv").write_text(
        f"Subject,Mass (kg),Affected side\nST01,{PLACEHOLDER_MASS_KG},{PLACEHOLDER_SIDE}\n")
    (tmp_path / "clinical.csv").write_text(f"Subject,Mini-BESTest\nST01,{PLACEHOLDER_MINIBEST}\n")

    for signal in ("angle", "moment"):
        result = gait_deviation("ST01", controls, task, signal, tmp_path)
        assert result.value is not None, str(result)
    assert "hip_rotation_moment" in str(result)  # empty in ST01's treadmill files
    assert subject_info("ST01", tmp_path)["Mini-BESTest"] == PLACEHOLDER_MINIBEST
    _, messages = compare_groups(["ST01"], controls, task, tmp_path)
    assert not [m for m in messages if "needs" in m.lower() or "no angle" in m]


def test_gait_score_from_own_exports(synthetic):
    """A clinician's folders of PKMAS exports, one folder per person."""
    patient = synthetic / "gait_mat" / "patient"
    healthy = sorted((synthetic / "gait_mat" / "healthy").iterdir())

    def score(person):
        out = run(MGS, "--no-show", "--subject-file", person, "--reference-files", *healthy)
        return float(out.split("Multifeature gait score: ")[1].split("/")[0])

    assert "NEEDS ADDITIONAL DATA" in run(MGS, "--no-show", "--subject-file", patient)
    assert 0 < score(patient) < 3.5 < 5 < score(healthy[2])


def test_data_check_reports_broken_files(synthetic, tmp_path):
    """An empty moment file, a broken time column and an empty file are findings, not crashes."""
    from Check_Data import check_trial

    folder = tmp_path / "AB91" / TASK
    shutil.copytree(synthetic / "AB91" / TASK, folder)
    moment = pd.read_csv(folder / f"AB91_{TASK}_moment.csv")
    moment.loc[:, moment.columns != "time"] = float("nan")
    moment.to_csv(folder / f"AB91_{TASK}_moment.csv", index=False)
    pd.read_csv(folder / f"AB91_{TASK}_grf.csv").assign(time=0.0).to_csv(
        folder / f"AB91_{TASK}_grf.csv", index=False)
    (folder / f"AB91_{TASK}_emg.csv").write_text("")
    findings = {f"{check} {message}" for check, message in check_trial("AB91", TASK, tmp_path, 60.0)}
    for expected in ("units moment has no valid samples", "time grf", "unreadable file emg", "sync ok"):
        assert any(f.startswith(expected) for f in findings), findings
