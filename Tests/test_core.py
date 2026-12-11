import shutil

import numpy as np
import pandas as pd
import pytest

from EPIC_Core.Curves import PARETIC, NON_PARETIC, split_side, trial_curves, trial_strides
from EPIC_Core.Data import MissingDataError, load_moments, load_signal, paretic_side
from EPIC_Core.Gait import heel_strikes, normalise_strides, strides, toe_off_percent
from EPIC_Core.Kinetics import joint_power, work_per_stride
from EPIC_Core.Signals import butter_lowpass, sampling_rate
from EPIC_Core.Sync import align_wearable, imu_lag
from Make_Synthetic_Data import STANCE, STRIDE, TASK


def test_power_is_moment_times_angular_velocity():
    time = np.arange(0, 1, 0.005)
    angles = pd.DataFrame({"time": time, "knee_angle_r": np.rad2deg(2 * time)})
    moments = pd.DataFrame({"time": time, "knee_angle_r_moment": np.ones_like(time)})
    np.testing.assert_allclose(joint_power(angles, moments)["knee_power_r"], 2)


def test_work_splits_into_positive_and_negative():
    time = np.linspace(0, 1, 1001)
    work = work_per_stride(time, np.where(time < 0.5, 4.0, -2.0), [(0, 1)]).iloc[0]
    assert work["positive"] == pytest.approx(2, abs=0.01)
    assert work["negative"] == pytest.approx(-1, abs=0.01)
    assert work["net"] == pytest.approx(1, abs=0.01)


def test_filter_removes_noise_without_delay_and_keeps_gaps():
    time = np.arange(0, 5, 0.005)
    clean = np.sin(2 * np.pi * time)
    noisy = clean + 0.5 * np.sin(2 * np.pi * 50 * time)
    np.testing.assert_allclose(butter_lowpass(noisy, 200)[200:-200], clean[200:-200], atol=0.01)
    noisy[400:410] = np.nan
    assert np.isnan(butter_lowpass(noisy, 200)).sum() == 10


@pytest.mark.parametrize("fs", [200, 1000, 2000])
def test_heel_strikes_do_not_depend_on_sampling_rate(fs):
    time = np.arange(0, 10, 1 / fs)
    on = ((time - 0.5) % 1.25 < 0.8) & (time >= 0.5)
    on &= ~((time > 0.6) & (time < 0.63))  # brief loss of contact is not a new step
    grf = pd.DataFrame({"time": time, "RForceY_Vertical": np.where(on, 700.0, 0.0)})
    np.testing.assert_allclose(heel_strikes(grf, "r"), np.arange(0.5, 10, 1.25)[:8], atol=0.006)


def test_toe_off(synthetic):
    grf = load_signal("AB91", TASK, "grf", synthetic)
    percent = toe_off_percent(grf, "l", strides(heel_strikes(grf, "l")))
    assert percent == pytest.approx(100 * STANCE, abs=1)


def test_strides_drop_missed_steps_and_normalise_by_time():
    assert strides([0, 1, 2, 4, 5]) == [(0, 1), (1, 2), (4, 5)]
    assert strides([0, 8, 16, 24]) == []  # one landing per lap is not a stride
    time = np.arange(0, 5, 0.005)
    curves = normalise_strides(time, np.sin(2 * np.pi * time), strides(np.arange(5)))
    np.testing.assert_allclose(curves, np.tile(np.sin(np.linspace(0, 2 * np.pi, 101)), (4, 1)), atol=1e-3)


@pytest.mark.parametrize("column, expected", [
    ("hip_flexion_l_moment", ("hip_flexion_moment", "l")),
    ("ankle_angle_r", ("ankle_angle", "r")),
    ("RForceY_Vertical", ("ForceY_Vertical", "r")),
    ("pelvis_tilt_moment", ("pelvis_tilt_moment", None)),
    ("EMG1", ("EMG1", None)),
    ("time", ("time", None)),
])
def test_split_side(column, expected):
    assert split_side(column) == expected


def test_paretic_limb_is_the_weak_one(synthetic):
    means = trial_curves("ST90", TASK, "moment", synthetic).means
    paretic = means[PARETIC]["ankle_angle_moment"].min()
    other = means[NON_PARETIC]["ankle_angle_moment"].min()
    assert other == pytest.approx(-1.3, abs=0.05)  # N·m/kg, so mass was divided out
    assert paretic == pytest.approx(other / 2, abs=0.05)


def test_limb_without_forces_is_estimated(synthetic, tmp_path):
    shutil.copytree(synthetic / "AB91" / TASK, tmp_path / "AB91" / TASK)
    shutil.copy(synthetic / "participants.csv", tmp_path)
    grf = tmp_path / "AB91" / TASK / f"AB91_{TASK}_grf.csv"
    pd.read_csv(grf).assign(RForceY_Vertical=np.nan).to_csv(grf, index=False)
    assert trial_strides("AB91", TASK, "l", tmp_path)[1] == "forces"
    found, source = trial_strides("AB91", TASK, "r", tmp_path)
    assert source == "moments"
    assert np.mean([b - a for a, b in found]) == pytest.approx(STRIDE, abs=0.02)
    assert any("R limb: no force data" in n for n in trial_curves("AB91", TASK, "angle", tmp_path).notes)


def test_unknown_paretic_side_is_an_error(synthetic):
    with pytest.raises(MissingDataError, match="paretic side"):
        paretic_side("ST99", synthetic)


@pytest.mark.parametrize("true_lag", [0, 40, -60])
def test_imu_lag_is_recovered(synthetic, true_lag):
    angle = load_signal("ST90", TASK, "angle", synthetic)
    imu = align_wearable(load_signal("ST90", TASK, "imu", synthetic), angle["time"])
    assert imu["time"].iloc[0] == angle["time"].iloc[0]
    rows = true_lag // 5
    imu = imu.assign(**{c: np.roll(imu[c], rows) for c in imu if c != "time"})
    for side in "lr":
        assert imu_lag(imu, angle, side).lag_ms == pytest.approx(true_lag, abs=5)


# ---- real data: skipped when Processed_Data is absent

def test_filter_matches_the_matlab_output(real):
    raw = load_signal("ST01", "normal_walk_1_1-2", "moment", real)
    shipped = load_signal("ST01", "normal_walk_1_1-2", "moment_filt", real)
    ours = butter_lowpass(raw.iloc[:, 1:].to_numpy(), sampling_rate(raw["time"]))
    np.testing.assert_allclose(ours[200:-200], shipped.iloc[200:-200, 1:], atol=1e-4)


def test_power_matches_the_shipped_file(real):
    task = "normal_walk_1_0-3"
    ours = joint_power(load_signal("ST04", task, "angle", real), load_signal("ST04", task, "moment", real))
    shipped = load_signal("ST04", task, "power", real)
    for column in ours.columns.drop("time"):
        np.testing.assert_allclose(ours[column][:-1], shipped[column][:-1], atol=1e-4)


def test_st04_strides_and_sync(real):
    task = "normal_walk_1_0-3"
    angle = load_signal("ST04", task, "angle", real)
    imu = align_wearable(load_signal("ST04", task, "imu", real), angle["time"])
    for side in "lr":
        found = strides(heel_strikes(load_signal("ST04", task, "grf", real), side))
        assert len(found) == 16
        assert all(2.0 < b - a < 2.7 for a, b in found)
        assert imu_lag(imu, angle, side).ok
    assert load_moments("ST04", task, real)["ankle_angle_l_moment"].min() > -1.5


def test_synthetic_stride_time(synthetic):
    found = strides(heel_strikes(load_signal("AB91", TASK, "grf", synthetic), "r"))
    assert np.mean([b - a for a, b in found]) == pytest.approx(STRIDE, abs=0.002)
