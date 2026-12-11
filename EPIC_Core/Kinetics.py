"""Joint power and work."""

import numpy as np
import pandas as pd

# OpenSim coordinate -> name used in <...>_power.csv
JOINTS = {
    "hip_flexion": "hip_flexion_power",
    "hip_adduction": "hip_adduction_power",
    "hip_rotation": "hip_rotation_power",
    "knee_angle": "knee_power",
    "ankle_angle": "ankle_power",
    "subtalar_angle": "subtalar_power",
}


def joint_power(angles, moments):
    """Power = joint moment x joint angular velocity (positive = generation).

    Angles in degrees. Moments in N·m/kg give W/kg; moments in N·m give W. Angular
    velocity is the derivative of the joint angle, not an IMU segment velocity.
    """
    time = angles["time"].to_numpy(dtype=float)
    out = {"time": time}
    for joint, name in JOINTS.items():
        for side in "rl":
            angle, moment = f"{joint}_{side}", f"{joint}_{side}_moment"
            if angle in angles and moment in moments:
                velocity = np.gradient(np.deg2rad(angles[angle].to_numpy(dtype=float)), time)
                torque = np.interp(time, moments["time"], moments[moment], left=np.nan, right=np.nan)
                out[f"{name}_{side}"] = torque * velocity
    return pd.DataFrame(out)


def work_per_stride(time, power, stride_list):
    """Positive, negative and net work for each stride (J/kg if power is W/kg)."""
    time = np.asarray(time, dtype=float)
    power = np.asarray(power, dtype=float)
    rows = []
    for start, end in stride_list:
        inside = (time >= start) & (time <= end)
        p, t = power[inside], time[inside]
        if len(p) < 10 or not np.isfinite(p).all():
            continue
        positive = np.trapezoid(np.maximum(p, 0), t)
        negative = np.trapezoid(np.minimum(p, 0), t)
        rows.append({"positive": positive, "negative": negative, "net": positive + negative})
    return pd.DataFrame(rows, columns=["positive", "negative", "net"])
