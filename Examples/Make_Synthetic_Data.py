"""
Write a small made-up dataset with the same layout as Processed_Data.

    python Examples/Make_Synthetic_Data.py Synthetic_Data
    python Visualization/Comparison.py --data-root Synthetic_Data --task normal_walk_1_0-6

It holds one stroke survivor (ST90), five able-bodied people (AB91-AB95), a standing
trial, gait mat exports (gait_mat/) and files for the converters (converters/).
Run_All.py runs every tool on it.

Nothing here comes from a participant. The curves are simple bumps: good for trying
the tools and testing the code, not for science.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

TASK = "normal_walk_1_0-6"
STANDING = "quiet_standing_1"
ABLE_BODIED = ["AB91", "AB92", "AB93", "AB94", "AB95"]
STROKE = "ST90"  # left side paretic
STRIDE, STANCE, DURATION, FS, FS_GRF, FS_EMG = 1.2, 0.64, 24.0, 200, 1000, 2000
WEARABLE_CLOCK_OFFSET = 2.5
JOINTS = ["hip_flexion", "hip_adduction", "hip_rotation", "knee_angle", "ankle_angle", "subtalar_angle"]

# Gait mat columns: value for a typical healthy adult, and its step-to-step SD
GAIT_MAT = {
    "First Contact (sec.)": (5, 3), "Cadence (steps/min.)": (110, 3), "Step Time (sec.)": (0.55, 0.02),
    "Stride Time (sec.)": (1.1, 0.03), "Stance Time (sec.)": (0.68, 0.02),
    "Swing Time (sec.)": (0.42, 0.015), "Single Support (sec.)": (0.42, 0.015),
    "Total D. Support (sec.)": (0.26, 0.02), "Stance %": (62, 1), "Swing %": (38, 1),
    "Single Support %": (38, 1), "Total D. Support %": (24, 1.5), "Step Length (cm.)": (70, 2),
    "Stride Length (cm.)": (140, 3), "Stride Width (cm.)": (9, 2), "Foot Length (cm.)": (27, 0.5),
    "Foot Width (cm.)": (10, 0.3), "Foot Area (cm. x cm.)": (270, 8),
    "Toe In/Out Angle (degrees)": (6, 2), "Velocity (cm./sec.)": (127, 4),
}


def bump(phase, centre, width):
    """Smooth periodic bump, height 1 at `centre` (phase 0-1)."""
    return np.exp((np.cos(2 * np.pi * (phase - centre)) - 1) / (2 * np.pi * width) ** 2)


def limb(phase, size, strength):
    """Angles (deg) and moments (N·m/kg) of one limb, in OpenSim signs."""
    angles = {
        "hip_flexion": size * 25 * np.cos(2 * np.pi * phase),
        "hip_adduction": size * 6 * bump(phase, 0.2, 0.12),
        "hip_rotation": size * 4 * np.sin(2 * np.pi * phase),
        "knee_angle": -size * strength * 60 * bump(phase, 0.73, 0.08) - 5,
        "ankle_angle": size * 12 * bump(phase, 0.45, 0.12) - 5,
        "subtalar_angle": size * 3 * np.sin(2 * np.pi * phase),
    }
    moments = {
        "hip_flexion": -0.5 * np.cos(2 * np.pi * phase),
        "hip_adduction": -0.8 * size * bump(phase, 0.3, 0.14),
        "hip_rotation": 0.1 * size * np.sin(2 * np.pi * phase),
        "knee_angle": 0.4 * size * bump(phase, 0.15, 0.07),
        "ankle_angle": -1.3 * size * strength * bump(phase, 0.48, 0.09),
        "subtalar_angle": 0.1 * size * bump(phase, 0.4, 0.1),
    }
    return angles, moments


def write_subject(root, name, mass, size, paretic=None):
    folder = Path(root) / name / TASK
    folder.mkdir(parents=True, exist_ok=True)

    def save(signal, table):
        pd.DataFrame(table).to_csv(folder / f"{name}_{TASK}_{signal}.csv", index=False)

    time = np.arange(0, DURATION, 1 / FS)
    time_grf = np.arange(0, DURATION, 1 / FS_GRF)
    angle, moment, grf, imu = {"time": time}, {"time": time}, {"time": time_grf}, {}
    time_emg = np.arange(0, DURATION, 1 / FS_EMG)
    insole, emg, flag = {}, {"time": time_emg}, {"time": time}
    rng = np.random.default_rng(int(name[2:]))
    for side, start in (("r", 0.3), ("l", 0.3 + STRIDE / 2)):
        strength = 0.5 if side == paretic else 1.0
        angles, moments = limb(((time - start) / STRIDE) % 1, size, strength)
        for joint in JOINTS:
            angle[f"{joint}_{side}"] = angles[joint]
            moment[f"{joint}_{side}_moment"] = moments[joint] * mass
        phase = ((time_grf - start) / STRIDE) % 1
        force = mass * 9.81 * np.sqrt(np.sin(np.pi * np.minimum(phase / STANCE, 1)).clip(0))
        s = side.upper()
        grf |= {f"{s}ForceX": 0 * force, f"{s}ForceY_Vertical": force, f"{s}ForceZ": 0 * force,
                f"{s}COPX": 0.1 * phase, f"{s}COPY_Vertical": 0 * force, f"{s}COPZ": 0 * force}
        thigh = np.gradient(angles["hip_flexion"], time)
        shank = thigh + np.gradient(angles["knee_angle"], time)
        for segment, gyro in (("Thigh", thigh), ("Shank", shank)):
            for axis in "XYZ":
                imu[f"{s}{segment}_ACC{axis}"] = 0 * time
                imu[f"{s}{segment}_GYRO{axis}"] = gyro if axis == "Z" else 0 * time
        slow = np.interp(time, time_grf, phase)
        insole |= {f"{s}COP_AP": 0.2 * slow, f"{s}COP_ML": 0.01 * np.sin(2 * np.pi * slow),
                   f"{s}VerticalF": np.interp(time, time_grf, force)}
        flag[f"{s}_flag"] = np.ones(len(time), dtype=int)
        for muscle, centre in enumerate(np.linspace(0, 0.875, 8), start=1 if s == "L" else 9):
            burst = strength * bump(((time_emg - start) / STRIDE) % 1, centre, 0.06)
            emg[f"EMG{muscle}"] = 1e-4 * (0.05 + burst) * rng.standard_normal(len(time_emg))
    save("angle", angle)
    save("moment", moment)
    save("grf", grf)
    save("imu", {"time": time + WEARABLE_CLOCK_OFFSET, **imu})
    save("insole", {"time": time + WEARABLE_CLOCK_OFFSET, **insole})
    save("emg", emg)
    save("activity_flag", flag)


def write_standing(root, name, mass, sway):
    """Quiet standing: half the weight on each foot and a slowly drifting pressure centre."""
    folder = Path(root) / name / STANDING
    folder.mkdir(parents=True, exist_ok=True)
    time = np.arange(0, 20, 1 / FS)
    grf = {"time": time}
    for s in "RL":
        grf |= {f"{s}ForceX": 0 * time, f"{s}ForceY_Vertical": np.full_like(time, mass * 9.81 / 2),
                f"{s}ForceZ": 0 * time, f"{s}COPX": sway * np.sin(2 * np.pi * 0.5 * time),
                f"{s}COPY_Vertical": 0 * time, f"{s}COPZ": sway * np.cos(2 * np.pi * 0.3 * time)}
    pd.DataFrame(grf).to_csv(folder / f"{name}_{STANDING}_grf.csv", index=False)


def write_gait_mat(path, scale=1.0, asymmetry=1.0, unsteadiness=1.0, person=None):
    """One walk in the layout of a PKMAS .txt export (UTF-16, tab-separated).

    `person` is a number that gives someone their own small differences in every column.
    """
    own = np.ones(len(GAIT_MAT)) if person is None else np.random.default_rng(person).normal(1, 0.07, len(GAIT_MAT))
    rows = [("Mean", "", scale, 0), ("Mean", "Left", scale * asymmetry, 0), ("Mean", "Right", scale, 0),
            ("S.D.", "", 0, unsteadiness)]
    lines = ["Synthetic gait mat export", "\t".join(["", "", *GAIT_MAT])]
    for label, side, mean_factor, sd_factor in rows:
        values = [(mean * mean_factor + sd * sd_factor) * o for (mean, sd), o in zip(GAIT_MAT.values(), own)]
        lines.append("\t".join([label, side, *(f"{v:.4f}" for v in values)]))
    lines.insert(-1, "\t".join(["Ratio", "L/R", *[f"{asymmetry:.4f}"] * len(GAIT_MAT)]))
    lines.append("\t".join(["%CV", "", *(f"{100 * sd / mean:.4f}" for mean, sd in GAIT_MAT.values())]))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines), encoding="utf-16")


def write_converter_files(folder):
    """An OpenSim .sto file, and a .c3d file if ezc3d is installed."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    time = np.arange(0, 2, 1 / FS)
    rows = "\n".join(f"{t:.4f}\t{np.sin(2 * np.pi * t):.6f}" for t in time)
    (folder / "trial.sto").write_text(
        f"Synthetic moments\nversion=1\nnRows={len(time)}\nnColumns=2\ninDegrees=no\nendheader\n"
        f"time\tknee_angle_r_moment\n{rows}\n")
    try:
        import ezc3d
    except ImportError:
        return
    c3d = ezc3d.c3d()
    c3d["parameters"]["POINT"]["RATE"]["value"] = [float(FS)]
    c3d["parameters"]["ANALOG"]["RATE"]["value"] = [float(FS_EMG)]
    c3d["parameters"]["ANALOG"]["LABELS"]["value"] = ["Sensor 1.EMG1", "Force.Fz1"]
    c3d["data"]["points"] = np.zeros((4, 0, len(time)))
    emg = np.sin(2 * np.pi * 50 * np.arange(len(time) * FS_EMG // FS) / FS_EMG)
    c3d["data"]["analogs"] = np.stack([emg, 0 * emg])[None]
    c3d.write(str(folder / "trial.c3d"))


def build(root):
    """Write the dataset and its participants.csv; returns the folder."""
    root = Path(root)
    people = [{"Subject": STROKE, "Weight (kg)": 80.0, "Paretic side (L/R)": "L",
               "Overground walking speed (m/s)": 0.6, "Balance Score (MiniBEST)": 20}]
    write_subject(root, STROKE, 80.0, 1.0, paretic="l")
    write_standing(root, STROKE, 80.0, sway=0.02)
    for walk, change in (("walk1", 0.99), ("walk2", 1.01)):
        write_gait_mat(root / "gait_mat" / "patient" / f"{walk}.txt", 0.9 * change, 1.06, 1.2)
        for i, scale in enumerate([0.92, 0.97, 1.0, 1.04, 1.07], start=1):
            write_gait_mat(root / "gait_mat" / "healthy" / f"person{i}" / f"{walk}.txt",
                           scale * change, [0.96, 0.99, 1.02, 1.03, 1.05][i - 1], scale, person=i)
    write_converter_files(root / "converters")
    for name, mass, size in zip(ABLE_BODIED, [60, 68, 75, 82, 90], [0.92, 0.97, 1.0, 1.04, 1.1]):
        write_subject(root, name, float(mass), size)
        write_standing(root, name, float(mass), sway=0.005 * size)
        people.append({"Subject": name, "Weight (kg)": float(mass)})
    pd.DataFrame(people).to_csv(root / "participants.csv", index=False)
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Write a synthetic dataset")
    parser.add_argument("folder", nargs="?", default="Synthetic_Data")
    print(f"Wrote {build(parser.parse_args().folder).resolve()}")
