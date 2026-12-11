"""
Check every trial for problems before analysis.

    python Check_Data.py                      # everything in Processed_Data
    python Check_Data.py --subjects ST04 AB02

Prints one line per finding and writes Outputs/data_check.csv.
"""

import argparse

import numpy as np
import pandas as pd

from EPIC_Core.Curves import is_stroke
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, body_mass, list_subjects, list_tasks,
    load_signal, moment_columns, moments_are_per_kg, output_path, paretic_side,
)
from EPIC_Core.Signals import butter_lowpass, sampling_rate
from EPIC_Core.Sync import align_wearable, imu_lag

SIGNALS = ["angle", "velocity", "moment", "moment_filt", "power", "grf", "imu", "insole",
           "emg", "activity_flag"]
RATES = {"emg": 2000}  # Table S1; every other signal is 200 Hz
G = 9.81


def check_moment_filt(raw, filtered):
    """Say what moment_filt really is, compared with moment."""
    columns = [c for c in moment_columns(raw) if c in filtered and raw[c].notna().any()]
    if not columns:
        return "moment_filt and moment have no columns in common"
    a, b = raw[columns].to_numpy(float), filtered[columns].to_numpy(float)
    if a.shape != b.shape:
        return "moment_filt and moment have different lengths"
    scale = np.nanmedian(a[np.abs(a) > 0.01] / b[np.abs(a) > 0.01])
    if np.nanmax(np.abs(a / scale - b)) < 1e-6:
        return f"moment_filt is moment divided by {scale:.1f}, not filtered"
    error = np.nanpercentile(np.abs(butter_lowpass(a, sampling_rate(raw['time'])) - b), 95)
    if error > 0.02:
        return f"moment_filt is not the paper's 6 Hz filter of moment (95% error {error:.3f})"
    return None


def check_forces(grf):
    """Estimated body mass (None if unclear) and fraction of time with both feet off."""
    r, l = grf["RForceY_Vertical"], grf["LForceY_Vertical"]
    if r.isna().all() or l.isna().all():
        return None, None
    both = r.notna() & l.notna()
    flight = float(((r < 20) & (l < 20) & both).mean())
    total = r.fillna(0) + l.fillna(0)
    return float(total.mean() / G), flight


def check_limb_load(moment):
    """Yield a message if one limb stops carrying load part-way through a walking trial."""
    time = moment["time"] - moment["time"].iloc[0]
    for side in "lr":
        load = -moment[f"hip_adduction_{side}_moment"]
        if load.isna().all():
            continue
        peaks = load.groupby(time // 5).max()[: int(time.iloc[-1] // 5)]
        lost = peaks[peaks < 0.4 * peaks.median()]
        if len(lost):
            yield (f"{side.upper()} limb carries almost no load from {lost.index[0] * 5:.0f} s, "
                   "so that part is not usable walking data")


def check_imu_units(imu):
    """Yield a message for sensors not in m/s² and deg/s (Table S1)."""
    sensors = sorted({c[:-5] for c in imu if c.endswith("_ACCX")})
    in_g = [s for s in sensors
            if np.sqrt((imu[[f"{s}_ACC{a}" for a in "XYZ"]] ** 2).sum(axis=1, min_count=3)).median() < 3]
    in_rad = [s for s in sensors
              if imu[[f"{s}_GYRO{a}" for a in "XYZ"]].abs().quantile(0.99).max() < 10]
    if in_g:
        yield f"acceleration looks like g, the paper says m/s²: {', '.join(in_g)}"
    if in_rad:
        yield f"angular velocity looks like rad/s, the paper says deg/s: {', '.join(in_rad)}"


def check_trial(subject, task, root, mass):
    """Yield (check, message) for one trial."""
    tables = {}
    for signal in SIGNALS:
        try:
            tables[signal] = load_signal(subject, task, signal, root)
        except MissingDataError:
            yield "missing file", signal
        except ValueError as error:  # empty or damaged file
            yield "unreadable file", f"{signal}: {error}"
    for signal, df in list(tables.items()):
        try:
            rate, expected = sampling_rate(df["time"]), RATES.get(signal, 200)
        except ValueError as error:
            yield "time", f"{signal}: {error}, so this file is not checked further"
            del tables[signal]
            continue
        if abs(rate / expected - 1) > 0.01:
            yield "sampling rate", f"{signal}: {rate:.0f} Hz, the paper says {expected} Hz"
        if df["time"].isna().any():
            yield "time", f"{signal}: {df['time'].isna().sum()} rows have no time"
        empty = [c for c in df if df[c].isna().all()]
        if empty:
            yield "empty columns", f"{signal}: {', '.join(empty)}"
        flat = [c for c in df if c != "time" and df[c].nunique() == 1]
        if flat and signal == "emg":
            yield "flat channels", f"emg: {', '.join(flat)}"
    moment = tables.get("moment")
    if moment is not None and not moment[moment_columns(moment)].notna().any(axis=None):
        yield "units", "moment has no valid samples, so it is not checked further"
        moment = None
    if moment is not None and not moments_are_per_kg(moment):
        yield "units", "moment is in N·m, the paper says N·m/kg"
    if moment is not None and "moment_filt" in tables:
        message = check_moment_filt(moment, tables["moment_filt"])
        if message:
            yield "moment_filt", message
    walking = "walk" in task
    if walking and "grf" in tables:
        estimate, flight = check_forces(tables["grf"])
        if estimate and mass and abs(estimate / mass - 1) > 0.05:
            yield "body mass", f"forces suggest {estimate:.1f} kg, participant file says {mass:.1f} kg"
        if flight and flight > 0.1:
            yield "gait", f"both feet off the ground {flight:.0%} of the time: this is running"
    if walking and moment is not None:
        for message in check_limb_load(moment):
            yield "limb load", message
    if walking and "imu" in tables:
        for message in check_imu_units(tables["imu"]):
            yield "units", message
    if walking and "insole" in tables and "grf" in tables:
        for side in "LR":
            ratio = (tables["insole"][f"{side}VerticalF"].mean()
                     / tables["grf"][f"{side}ForceY_Vertical"].mean())
            if np.isfinite(ratio) and not 0.67 < ratio < 1.5:
                yield "insole", f"{side} insole force is {ratio:.1f} times the force-plate force"
    angle = tables.get("angle")
    for signal in ("imu", "insole"):
        if signal in tables and angle is not None:
            start = tables[signal]["time"].iloc[0] - angle["time"].iloc[0]
            if abs(start) > 0.02:
                yield "clock", f"{signal} time starts {start:.2f} s after OpenSim time (corrected on load)"
    if "imu" in tables and angle is not None:
        try:
            imu = align_wearable(tables["imu"], angle["time"])
            for side in "lr":
                sync = imu_lag(imu, angle, side)
                yield ("sync ok" if sync.ok else "SYNC"), (
                    f"{side.upper()} IMU is {sync.lag_ms:+.0f} ms from OpenSim (r = {sync.r:.3f})"
                )
        except MissingDataError as error:
            yield "sync not checked", str(error)


def main():
    parser = argparse.ArgumentParser(description="Check trials for data problems")
    parser.add_argument("--subjects", nargs="+")
    add_data_root_argument(parser)
    args = parser.parse_args()
    rows = []
    try:
        subjects = args.subjects or list_subjects(args.data_root)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")
        return
    for subject in subjects:
        mass = None
        wanted = [body_mass, paretic_side] if is_stroke(subject) else [body_mass]
        for lookup in wanted:
            try:
                value = lookup(subject, args.data_root)
                mass = value if lookup is body_mass else mass
            except MissingDataError as error:
                rows.append((subject, "", "participant", str(error)))
        for task in list_tasks(subject, args.data_root):
            rows += [(subject, task, *r) for r in check_trial(subject, task, args.data_root, mass)]
    report = pd.DataFrame(rows, columns=["subject", "task", "check", "finding"])
    for (subject, task), part in report.groupby(["subject", "task"], sort=False):
        print(f"\n{subject} {task}")
        for _, row in part.iterrows():
            print(f"  {row['check']}: {row['finding']}")
    path = output_path("data_check.csv")
    report.to_csv(path, index=False)
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
