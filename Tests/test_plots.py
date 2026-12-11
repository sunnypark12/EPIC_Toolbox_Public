import argparse

import numpy as np
import pytest

from EPIC_Core import Plotting
from EPIC_Core.Data import load_signal
from Make_Synthetic_Data import STROKE, TASK
from Plot_Stroke import Plot_Common as common


@pytest.fixture
def trial(synthetic):
    args = argparse.Namespace(subject=STROKE, task=TASK, data_root=synthetic, no_show=False)
    return args, common.find_strides(args), Plotting.limb_style(STROKE, synthetic)


def test_signs_match_the_paper(trial):
    args, found, limbs = trial
    page = common.signal_pages(args, "angle", found, limbs)[0]
    knee = next(p for p in page.panels if p.title.startswith("Knee"))
    assert knee.lines["r"].y.max() == pytest.approx(65, abs=1)  # flexion up
    assert load_signal(STROKE, TASK, "angle", args.data_root)["knee_angle_r"].min() < -60
    page = common.signal_pages(args, "moment", found, limbs)[0]
    ankle = next(p for p in page.panels if p.title.startswith("Ankle"))
    assert ankle.lines["r"].y.max() == pytest.approx(1.3, abs=0.05)  # plantarflexion up


def test_paretic_is_red(trial):
    _, _, limbs = trial
    assert limbs.labels["l"] == "Paretic" and limbs.colors["l"] == Plotting.PARETIC


def test_window(trial, monkeypatch, tmp_path):
    """Open the window without a screen and use every control."""
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from Plot_Stroke import Viewer

    app = widgets.QApplication.instance() or widgets.QApplication([])
    args, found, limbs = trial
    tabs = {s: common.signal_pages(args, s, found, limbs, over_time=s == "emg")
            for s in ("angle", "imu", "emg")}
    saved = []
    monkeypatch.setattr(Viewer, "save_page", lambda *a, **k: saved.append(a) or tmp_path / "x.png")
    window = Viewer.Window(args, tabs)
    window.show()
    app.processEvents()

    window.limbs["l"].setChecked(False)
    assert window.view.hidden == {"l"}
    window.limbs["l"].setChecked(True)
    window.strides.setChecked(True)
    window.view.zoom(0.5)
    assert np.ptp(window.view.view) == pytest.approx(50)
    window.reset()
    assert window.view.view == (0, 100)
    for panel in window.view.page.panels[:3]:
        window.detail.show_panel(panel, window.view)
    window.detail.save()
    window.save()
    window.tabs.setCurrentIndex(1)
    window.choice.setCurrentIndex(1)
    window.open_page(1)
    window.tabs.setCurrentIndex(2)
    window.toggle_play()
    window.step()
    assert window.timer.isActive()
    window.view.reveal(window.view.page.full_view[1] - 1)  # the view follows the playback
    assert window.view.view[1] == pytest.approx(window.view.page.full_view[1])
    window.stop()
    window.save_all()
    assert len(saved) == 2 + sum(len(p) for p in tabs.values())
    window.close()
    app.processEvents()


def test_changing_tabs_while_playing(trial, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    widgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from Plot_Stroke import Viewer

    app = widgets.QApplication.instance() or widgets.QApplication([])
    args, found, limbs = trial
    tabs = {s: common.signal_pages(args, s, found, limbs, over_time=True) for s in ("angle", "grf", "imu")}
    errors = []
    monkeypatch.setattr("sys.excepthook", lambda *error: errors.append(error))
    window = Viewer.Window(args, tabs, play=True)
    for index in (2, 0, 1):  # tabs not drawn yet, and one drawn before
        first = window.playing
        window.step()
        window.tabs.setCurrentIndex(index)
        assert not window.timer.isActive()
        assert all(len(a.get_xdata()) == len(line.x) for _, line, a in first.drawn.lines)  # whole again
        window.toggle_play()
        window.step()
        assert window.playing is window.view
    window.close()
    app.processEvents()
    assert not errors
