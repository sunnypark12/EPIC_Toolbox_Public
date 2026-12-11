"""Put wearable sensors (IMU, insole) on the OpenSim clock and check that they match."""

from dataclasses import dataclass

import numpy as np

from .Data import MissingDataError
from .Signals import butter_lowpass, sampling_rate


def align_wearable(wearable, reference_time):
    """Return the wearable table with its time column on the reference clock.

    Some exports keep the sensor computer's own clock: it starts at a different
    value (2.21 s in ST04) and has bursty arrival times, although the rows are one
    evenly spaced sample each. Matching those files by timestamp is wrong by the
    clock offset, so rows are matched in order instead.
    """
    ref = np.asarray(reference_time, dtype=float)
    df = wearable[wearable["time"].notna()].reset_index(drop=True)
    n = min(len(df), len(ref))
    if np.allclose(df["time"].to_numpy()[:n], ref[:n], atol=2e-3) and abs(len(df) - len(ref)) <= 2:
        return df.iloc[:n].assign(time=ref[:n])
    rate, ref_rate = sampling_rate(df["time"]), sampling_rate(ref)
    if abs(rate / ref_rate - 1) > 0.01 or abs(len(df) - len(ref)) > 0.05 * ref_rate:
        raise MissingDataError(
            f"cannot align sensors: {len(df)} rows at {rate:.1f} Hz against "
            f"{len(ref)} rows at {ref_rate:.1f} Hz"
        )
    return df.iloc[:n].assign(time=ref[:n])


@dataclass
class SyncResult:
    side: str
    lag_ms: float  # positive: the IMU is late
    r: float  # agreement at that lag
    r_unshifted: float  # agreement as the files are

    @property
    def ok(self):
        return abs(self.lag_ms) <= 25 and self.r >= 0.9


def imu_lag(imu, angles, side, max_lag_s=0.5):
    """Delay between IMU and OpenSim, from knee angular velocity measured both ways.

    Thigh and shank gyros together determine knee angular velocity. They are
    regressed on the OpenSim value at each delay; the best fit is the actual delay.
    Both tables must already be on one clock (see align_wearable).
    """
    s = side.upper()
    gyros = [
        c for c in imu.columns
        if c.startswith(s) and "GYRO" in c and ("Shank" in c or "high" in c)
    ]
    knee = f"knee_angle_{side.lower()}"
    if not any("Shank" in c for c in gyros) or not any("high" in c for c in gyros):
        raise MissingDataError(f"{s} thigh and shank gyroscopes")
    if knee not in angles:
        raise MissingDataError(knee)
    time = angles["time"].to_numpy(dtype=float)
    fs = sampling_rate(time)
    n = min(len(imu), len(angles))
    target = butter_lowpass(np.gradient(angles[knee].to_numpy(dtype=float), time), fs)[:n]
    x = butter_lowpass(imu[gyros].to_numpy(dtype=float), fs)[:n]
    if not (np.isfinite(target).all() and np.isfinite(x).all()):
        raise MissingDataError(f"gap-free {s} gyroscope and knee data")

    shift = int(round(max_lag_s * fs))
    window = slice(shift, n - shift)
    y = target[window]
    if len(y) < fs:
        raise MissingDataError("a trial of at least 2 s")

    def agreement(k):
        a = np.c_[x[shift + k:n - shift + k], np.ones(len(y))]
        fit = a @ np.linalg.lstsq(a, y, rcond=None)[0]
        return np.corrcoef(fit, y)[0, 1]

    scores = {k: agreement(k) for k in range(-shift, shift + 1)}
    best = max(scores, key=scores.get)
    return SyncResult(side, 1000 * best / fs, scores[best], scores[0])
