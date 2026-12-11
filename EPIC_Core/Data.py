"""Find and load trials: Processed_Data/<SUBJECT>/<TASK>/<SUBJECT>_<TASK>_<signal>.csv"""

import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .Signals import butter_lowpass, sampling_rate

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "Outputs"

# The same signal has different file names in different exports.
SIGNAL_ALIASES = {
    "insole": ["insole", "insole_sim"],
    "activity_flag": ["activity_flag", "flag"],
    "imu": ["imu", "imu_sim"],
}

MASS_COLUMNS = ["Weight (kg)", "Mass (kg)", "Weight", "Mass"]
SIDE_COLUMNS = ["Paretic side (L/R)", "Paretic side", "Affected side"]

# Joint moments never get near this many N·m/kg, but raw N·m moments always do.
MAX_PLAUSIBLE_NM_PER_KG = 8.0


class MissingDataError(Exception):
    """Something the calculation needs is not in the dataset."""


def data_root(path=None):
    """Data folder: the argument, else $EPIC_DATA_ROOT, else <repo>/Processed_Data."""
    root = Path(path or os.environ.get("EPIC_DATA_ROOT") or REPO_ROOT / "Processed_Data")
    if not root.is_dir():
        raise MissingDataError(
            f"Data folder not found: {root}. Use --data-root or set EPIC_DATA_ROOT."
        )
    return root


def add_data_root_argument(parser):
    parser.add_argument(
        "--data-root",
        default=None,
        help="Processed_Data folder (default: $EPIC_DATA_ROOT, then ./Processed_Data)",
    )


def output_path(*parts):
    """Path inside Outputs/ (git-ignored), creating folders as needed."""
    path = OUTPUT_DIR.joinpath(*parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def trial_file(subject, task, signal, root=None):
    """Path of one signal file, or None if the trial does not have it."""
    folder = data_root(root) / subject / task
    for name in SIGNAL_ALIASES.get(signal, [signal]):
        path = folder / f"{subject}_{task}_{name}.csv"
        if path.exists():
            return path
    return None


def load_signal(subject, task, signal, root=None):
    """Load one signal with its time column named 'time'."""
    path = trial_file(subject, task, signal, root)
    if path is None:
        raise MissingDataError(f"{subject}/{task} has no {signal} file")
    df = pd.read_csv(path).rename(columns={"Time": "time"})
    if "time" not in df.columns:
        raise MissingDataError(f"{path.name} has no time column")
    return df


def subject_info(subject, root=None):
    """Participant details as a dict ({} if there are none).

    Joins this subject's row from every CSV directly inside the data folder whose first
    column is the subject (participants.csv, a clinical-score file). Anything not found
    there comes from <SUBJECT>_subject_info.csv in the subject or task folders.
    """
    root = data_root(root)
    info = {}
    folder = root / subject
    if folder.is_dir():
        name = f"{subject}_subject_info.csv"
        for path in [folder / name, *sorted(folder.glob(f"*/{name}"))]:
            if path.exists():
                info = pd.read_csv(path).iloc[0].to_dict()
                break
    for path in sorted(root.glob("*.csv")):
        table = pd.read_csv(path)
        rows = table[table.iloc[:, 0].astype(str).str.strip() == subject]
        if len(rows):
            info |= {k: v for k, v in rows.iloc[0].items() if pd.notna(v)}
    return info


def first_value(info, columns):
    """First of `columns` that has a value, ignoring upper/lower case and spaces around."""
    known = {str(k).strip().lower(): v for k, v in info.items() if pd.notna(v)}
    return next((known[c.lower()] for c in columns if c.lower() in known), None)


def body_mass(subject, root=None):
    """Body mass in kg. Raises if unknown."""
    mass = first_value(subject_info(subject, root), MASS_COLUMNS)
    if mass is None:
        raise MissingDataError(
            f"body mass of {subject} (add 'Weight (kg)' to participants.csv or "
            f"{subject}_subject_info.csv)"
        )
    return float(mass)


def paretic_side(subject, root=None):
    """'l' or 'r'. Raises if unknown: guessing would silently swap the two limbs."""
    side = first_value(subject_info(subject, root), SIDE_COLUMNS)
    side = str(side).strip().lower()[:1] if side is not None else ""
    if side not in ("l", "r"):
        raise MissingDataError(
            f"paretic side of {subject} (add 'Paretic side (L/R)' to participants.csv "
            f"or {subject}_subject_info.csv)"
        )
    return side


def moment_columns(df):
    return [c for c in df.columns if c.endswith("_moment")]


def moments_are_per_kg(df):
    """True if the file is already in N·m/kg, False if it is in N·m."""
    values = df[moment_columns(df)].abs().to_numpy(dtype=float)
    if not np.isfinite(values).any():
        raise MissingDataError("moment file has no valid samples")
    return bool(np.nanpercentile(values, 99.5) < MAX_PLAUSIBLE_NM_PER_KG)


def load_moments(subject, task, root=None, per_kg=True):
    """Moments from <...>_moment.csv, low-pass filtered as in the paper.

    The files named moment.csv / moment_filt.csv are not consistent between
    subjects (units and filtering differ), so this starts from moment.csv, works
    out the units, divides by body mass if needed, and applies the filter itself.
    """
    df = load_signal(subject, task, "moment", root)
    columns = moment_columns(df)
    is_per_kg = moments_are_per_kg(df)
    if per_kg and not is_per_kg:
        df[columns] = df[columns] / body_mass(subject, root)
    elif not per_kg and is_per_kg:
        df[columns] = df[columns] * body_mass(subject, root)
    df[columns] = butter_lowpass(df[columns].to_numpy(), sampling_rate(df["time"]))
    return df


def list_subjects(root=None, prefix=""):
    """Subject folders (ST or AB and a number), optionally only those starting with prefix."""
    return sorted(
        p.name for p in data_root(root).iterdir()
        if p.is_dir() and re.fullmatch(r"(ST|AB)\d+", p.name) and p.name.startswith(prefix)
    )


def list_tasks(subject, root=None):
    """Task folders that hold trial files named for that task."""
    folder = data_root(root) / subject
    if not folder.is_dir():
        return []
    return sorted(
        p.name for p in folder.iterdir()
        if p.is_dir() and any(p.glob(f"{subject}_{p.name}_*.csv"))
    )
