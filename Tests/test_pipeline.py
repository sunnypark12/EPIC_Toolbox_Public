import numpy as np
import pandas as pd
import pytest

from Data_Processing_Pipeline.Extraction.Average_Gait_Data import average_files
from Data_Processing_Pipeline.Extraction.Gait_Mat_Feature_Extractor import GaitMatFeatureExtractor
from Data_Processing_Pipeline.Processing.Data_Loader import DataLoader
from Data_Processing_Pipeline.Processing.Trial_Consolidator import TrialConsolidator
from Data_Processing_Pipeline.Topics import (
    average, channels, consolidate, cut, findTimes, interpolate_data, normalize, segment_gait_cycles,
)
from EPIC_Core.Data import load_signal
from Make_Synthetic_Data import STRIDE, TASK, write_gait_mat
from Utilities.Hz_Converter import downsample


@pytest.fixture
def trial():
    time = np.arange(0, 2, 0.01)
    return pd.DataFrame({"time": time, "a": np.sin(2 * np.pi * time), "b": 3 * time})


def test_cut_and_find_times(trial):
    part = cut(trial, 0.495, 1.005)
    assert (part["time"].min(), part["time"].max()) == pytest.approx((0.5, 1.0))
    spans = findTimes(lambda df: df["a"] > 0.001, trial)
    np.testing.assert_allclose(spans, [(0.01, 0.49), (1.01, 1.49)], atol=1e-9)


def test_normalize(trial):
    scaled = normalize(trial.assign(c=5.0))
    assert scaled["a"].min() == 0 and scaled["a"].max() == 1
    assert (scaled["c"] == 0).all() and scaled["time"].equals(trial["time"])


def test_interpolate_makes_time_even(trial):
    uneven = trial.drop(index=range(50, 60)).reset_index(drop=True)
    even = interpolate_data(uneven)
    assert np.diff(even["time"]).std() < 1e-9
    np.testing.assert_allclose(even["b"], 3 * even["time"], atol=1e-9)


def test_average():
    trials = [pd.DataFrame({"a": [1.0, 2.0]}), pd.DataFrame({"a": [3.0, 6.0]})]
    mean, sd, high, low = average(trials)
    assert [list(x["a"]) for x in (mean, sd, high, low)] == [[2, 4], [1, 2], [3, 6], [1, 2]]
    with pytest.raises(ValueError):
        average([trials[0], trials[1].iloc[:1]])


def test_channels_and_consolidate(trial):
    topics = {"angle": trial, "flag": pd.Series([1] * len(trial), name="flag")}
    assert channels(topics, "angle") == ["time", "a", "b"] and channels(topics, "emg") == []
    joined, names = consolidate(topics)
    assert list(joined.columns) == ["angle_time", "angle_a", "angle_b", "flag"] == list(names["LongName"])
    assert list(consolidate(topics, short_names=True)[0].columns) == ["F1", "F2", "F3", "F4"]


def test_segments_and_consolidator(synthetic):
    grf = load_signal("AB91", TASK, "grf", synthetic)  # 1000 Hz, angles are 200 Hz
    angle = load_signal("AB91", TASK, "angle", synthetic)
    data = TrialConsolidator(angle, load_signal("AB91", TASK, "moment", synthetic)).align_data()
    assert {"knee_angle_r", "knee_angle_r_moment"} <= set(data)
    segments = segment_gait_cycles(data, grf, foot="right")
    assert len(segments) > 10
    for segment in segments:
        assert np.ptp(segment["time"]) == pytest.approx(STRIDE, abs=0.011)
    assert TrialConsolidator.merge_gait_cycles(segments)["Cycle"].nunique() == len(segments)


def test_downsampling_removes_aliases():
    time = np.arange(0, 2, 1 / 2000)
    table = pd.DataFrame({"time": time, "slow": np.sin(2 * np.pi * 5 * time),
                          "fast": np.sin(2 * np.pi * 410 * time)})
    result = downsample(table, 2000, 200)
    assert len(result) == 400
    inner = slice(40, -40)
    np.testing.assert_allclose(result["slow"][inner], np.sin(2 * np.pi * 5 * result["time"][inner]), atol=0.01)
    assert result["fast"][inner].abs().max() < 0.01  # would alias to 10 Hz without the filter


def test_opensim_file(synthetic):
    table = DataLoader.load_file(str(synthetic / "converters" / "trial.sto"))
    assert list(table.columns) == ["time", "knee_angle_r_moment"] and len(table) == 400


def test_c3d_file(synthetic, tmp_path, monkeypatch):
    pytest.importorskip("ezc3d")
    from Utilities import C3D_Converter

    output = tmp_path / "emg.csv"
    monkeypatch.setattr("sys.argv", ["x", str(synthetic / "converters" / "trial.c3d"), "-o", str(output)])
    C3D_Converter.main()
    table = pd.read_csv(output)
    assert list(table.columns) == ["time", "EMG1"]
    np.testing.assert_allclose(table["EMG1"], np.sin(2 * np.pi * 50 * table["time"]), atol=1e-5)


def test_gait_mat_exports_are_averaged(tmp_path):
    for walk, scale in (("a", 0.99), ("b", 1.01)):
        write_gait_mat(tmp_path / f"{walk}.txt", scale)
    parameters = GaitMatFeatureExtractor(tmp_path).get_all_parameters()
    assert parameters["Step Length (cm)"] == pytest.approx(70)
    assert parameters["Step Length SD (cm)"] == pytest.approx(2)
    assert len(average_files(sorted(tmp_path.iterdir()))) == 6
