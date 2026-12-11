import numpy as np
import pandas as pd
import pytest

from EPIC_Core.Curves import NON_PARETIC, PARETIC
from EPIC_Core.Data import MissingDataError
from EPIC_Core.Scores import (
    MGS_ASPECTS, compare_to_reference, deviation_index, fall_indicators, gait_deviation,
    multifeature_gait_score, sway_speed,
)
from Make_Synthetic_Data import ABLE_BODIED, TASK

NAMES = [name for aspect in MGS_ASPECTS.values() for name in aspect]


def walkway(rng, shift=0.0):
    return {n: rng.normal(1.0 + shift, 0.05) for n in NAMES}


def test_reference_comparison():
    reference = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert compare_to_reference(3, reference) == (0, 1)
    assert compare_to_reference(9, reference)[1] < 0.05
    assert compare_to_reference(-9, reference, worse="higher")[1] == 1
    with pytest.raises(MissingDataError):
        compare_to_reference(3, reference[:4])


def test_deviation_index_scale():
    rng = np.random.default_rng(0)
    controls = rng.normal(0, 1, (200, 50))
    healthy = [deviation_index(rng.normal(0, 1, 50), controls) for _ in range(300)]
    assert np.mean(healthy) == pytest.approx(100, abs=2)
    assert np.std(healthy) == pytest.approx(10, abs=2)
    assert deviation_index(rng.normal(0, 3, 50), controls) < 70


@pytest.mark.parametrize("signal", ["angle", "moment"])
def test_gait_deviation_ranks_the_limbs(synthetic, signal):
    result = gait_deviation("ST90", ABLE_BODIED, TASK, signal, synthetic)
    assert not result.missing
    assert result.value == result.details[PARETIC] < result.details[NON_PARETIC]


def test_gait_deviation_without_enough_controls(synthetic):
    result = gait_deviation("ST90", ABLE_BODIED[:2], TASK, "angle", synthetic)
    assert result.value is None
    assert "NEEDS ADDITIONAL DATA" in str(result) and "have 2" in str(result)


def test_gait_score():
    rng = np.random.default_rng(1)
    group = [walkway(rng) for _ in range(8)]
    average = {n: np.mean([g[n] for g in group]) for n in NAMES}
    average |= {n: 1.0 for n in MGS_ASPECTS["Symmetry"]}
    assert multifeature_gait_score(average, group).value == pytest.approx(10, abs=0.01)
    assert multifeature_gait_score(walkway(rng, shift=0.6), group).value < 1
    assert multifeature_gait_score(average, group[:1]).value is None


def test_fall_indicators(synthetic):
    result = fall_indicators("ST90", root=synthetic)
    assert result.value == 1  # walks at 0.6 m/s; Mini-BESTest 20 is above the cut-off
    assert "FLAG" in result.details["Walking speed"]
    assert len(result.missing) == 2
    assert fall_indicators("ST99", root=synthetic).value is None


def test_sway_speed():
    time = np.linspace(0, 10, 2001)
    grf = {"time": time}
    for s in "LR":
        grf |= {f"{s}ForceY_Vertical": np.full_like(time, 400.0),
                f"{s}COPX": 0.02 * time, f"{s}COPZ": 0 * time}
    assert sway_speed(pd.DataFrame(grf)) == pytest.approx(0.02)
