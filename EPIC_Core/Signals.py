"""Filtering and sampling-rate helpers."""

import numpy as np
from scipy.signal import butter, filtfilt


def sampling_rate(time):
    """Samples per second from a time column (robust to bursty timestamps)."""
    t = np.asarray(time, dtype=float)
    t = t[np.isfinite(t)]
    if len(t) < 2 or t[-1] <= t[0]:
        raise ValueError("time column does not increase")
    return (len(t) - 1) / (t[-1] - t[0])


def butter_lowpass(data, fs, cutoff=6.0, order=5):
    """Zero-lag low-pass Butterworth filter, column by column.

    Python version of applyZeroLagButterworth.m: gaps (NaN) split a column into
    segments that are filtered separately, and segments of 15 samples or fewer are
    returned unchanged. The edge padding matches MATLAB's filtfilt.
    """
    data = np.asarray(data, dtype=float)
    flat = data.reshape(len(data), -1)
    out = np.full_like(flat, np.nan)
    b, a = butter(order, cutoff / (fs / 2))
    pad = 3 * order
    for j in range(flat.shape[1]):
        valid = np.isfinite(flat[:, j]).astype(int)
        edges = np.flatnonzero(np.diff(np.r_[0, valid, 0]))
        for start, stop in zip(edges[::2], edges[1::2]):
            x = flat[start:stop, j]
            long_enough = stop - start > max(15, pad)
            out[start:stop, j] = filtfilt(b, a, x, padlen=pad) if long_enough else x
    return out.reshape(data.shape)
