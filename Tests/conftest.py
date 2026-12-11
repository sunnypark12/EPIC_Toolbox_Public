import os
import sys
from pathlib import Path

import pytest

os.environ["MPLBACKEND"] = "Agg"
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "Examples")]


@pytest.fixture(scope="session")
def synthetic(tmp_path_factory):
    from Make_Synthetic_Data import build

    return build(tmp_path_factory.mktemp("data"))


@pytest.fixture(scope="session")
def real():
    folder = ROOT / "Processed_Data"
    if not (folder / "ST04").is_dir() or not (folder / "ST01").is_dir():
        pytest.skip("Processed_Data is not available")
    return folder
