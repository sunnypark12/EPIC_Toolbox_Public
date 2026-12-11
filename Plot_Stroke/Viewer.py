"""The window of the plotting scripts: one tab per signal.

Move the mouse over a panel to read both limbs, scroll to move through time, and click
a panel to enlarge it.
"""

import time

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QMainWindow, QPushButton, QTabWidget,
    QVBoxLayout, QWidget,
)

from Plot_Stroke.Plot_Common import Page, draw_page, save_page


class PageView(FigureCanvasQTAgg):
    """One page with a crosshair readout, linked zoom and playback."""

    def __init__(self, page, on_click=None):
        super().__init__(Figure())
        self.hidden, self.strides, self.on_click = set(), False, on_click
        self.mpl_connect("draw_event", self._after_draw)
        self.mpl_connect("motion_notify_event", self._hover)
        self.mpl_connect("figure_leave_event", lambda event: self._clear_hover())
        self.mpl_connect("button_press_event", self._click)
        self.mpl_connect("scroll_event", lambda event: self.pan(-0.1 if event.button == "up" else 0.1))
        self.set_page(page)

    def set_page(self, page, view=None):
        self.page, self.view = page, view or page.first_view
        self.redraw()

    def redraw(self):
        self.figure.clear()
        self.drawn = draw_page(self.figure, self.page, self.view, self.hidden, self.strides)
        self.background = None
        style = {"animated": True, "visible": False}
        self.cursors = [ax.axvline(0, color="#555555", lw=0.8, zorder=5, **style) for ax in self.drawn.axes]
        self.readout = self.figure.text(
            0, 0, "", va="top", fontsize=10, linespacing=1.5, zorder=10,
            bbox={"boxstyle": "round,pad=0.5", "fc": "white", "ec": "#999999", "alpha": 0.95}, **style)
        self.readout.set_in_layout(False)
        self.draw_idle()

    def set_options(self, hidden, strides):
        self.hidden, self.strides = set(hidden), strides
        self.redraw()

    # ---- zoom: every panel shares its x axis
    def set_view(self, start, end):
        low, high = self.page.full_view
        width = min(max(end - start, 0.02 * (high - low)), high - low)
        start = min(max(start, low), high - width)
        self.view = (start, start + width)
        self.drawn.axes[0].set_xlim(self.view)
        if self.page.over_time:
            self.drawn.fit_y(*self.view)
        self.draw_idle()

    def zoom(self, factor):
        middle, half = np.mean(self.view), np.ptp(self.view) * factor / 2
        self.set_view(middle - half, middle + half)

    def pan(self, share):
        shift = share * np.ptp(self.view)
        self.set_view(self.view[0] + shift, self.view[1] + shift)

    def reset(self):
        self.set_view(*self.page.first_view)

    # ---- crosshair
    def _after_draw(self, event):
        self.background = self.copy_from_bbox(self.figure.bbox)

    def _hover(self, event):
        if self.background is None or event.inaxes not in self.drawn.axes:
            self._clear_hover()
            return
        panel = self.page.panels[self.drawn.axes.index(event.inaxes)]
        values, x = {}, None
        for side, line in sorted(panel.lines.items(), key=lambda item: item[1].label != "Paretic"):
            if side not in self.hidden:
                i = int(np.argmin(np.abs(line.x - event.xdata)))
                x, values[side] = line.x[i], line.y[i]
        if not values:
            return
        text = [f"{x:.2f} s" if self.page.over_time else f"{x:.0f}% of gait cycle"]
        text += [f"{panel.lines[s].label or 'Value'}: {v:.3g}" for s, v in values.items()]
        if {"l", "r"} <= set(values):
            # Paretic minus non-paretic, or left minus right
            first = "r" if panel.lines["r"].label == "Paretic" else "l"
            second = "l" if first == "r" else "r"
            text.append(f"Difference: {values[first] - values[second]:+.3g}")
        self.restore_region(self.background)
        for ax, cursor in zip(self.drawn.axes, self.cursors):
            cursor.set_xdata([x, x])
            cursor.set_visible(True)
            ax.draw_artist(cursor)
        width, height = self.figure.bbox.width, self.figure.bbox.height
        near_right = event.x > 0.75 * width
        self.readout.set(text="\n".join(text), visible=True, ha="right" if near_right else "left",
                         position=((event.x + (-14 if near_right else 14)) / width,
                                   max(event.y, 0.16 * height) / height))
        self.figure.draw_artist(self.readout)
        self.blit(self.figure.bbox)

    def _clear_hover(self):
        if self.background is not None and self.readout.get_visible():
            for artist in [*self.cursors, self.readout]:
                artist.set_visible(False)
            self.restore_region(self.background)
            self.blit(self.figure.bbox)

    def _click(self, event):
        if self.on_click and event.button == 1 and event.inaxes in self.drawn.axes:
            self.on_click(self.page.panels[self.drawn.axes.index(event.inaxes)])

    # ---- playback
    def reveal(self, now):
        """Show the lines only up to `now`; None shows them completely."""
        for _, line, artist in self.drawn.lines:
            end = None if now is None else np.searchsorted(line.x, now, side="right")
            artist.set_data(line.x[:end], line.y[:end])
        if now is not None and not self.view[0] <= now <= self.view[1]:
            self.set_view(now, now + np.ptp(self.view))
        self.draw_idle()


def swatch(color):
    pixels = QPixmap(14, 14)
    pixels.fill(QColor(color))
    return QIcon(pixels)


class DetailWindow(QWidget):
    """Enlarged view of the last panel that was clicked. There is only one."""

    def __init__(self, args):
        super().__init__()
        self.args, self.view = args, None
        self.resize(900, 560)
        self.box = QVBoxLayout(self)
        self.message = QLabel()
        button = QPushButton("Save this panel")
        button.clicked.connect(self.save)
        row = QHBoxLayout()
        row.addWidget(button)
        row.addWidget(self.message, 1)
        self.box.addLayout(row)

    def show_panel(self, panel, source):
        page = Page(panel.title, f"{source.page.file_name}_{panel.title.split(' /')[0].lower()}".replace(" ", "_").replace(",", ""),
                    f"{source.page.heading}", [panel], source.page.over_time, 1)
        if self.view is None:
            self.view = PageView(page)
            self.box.insertWidget(0, self.view, 1)
        self.view.hidden, self.view.strides = set(source.hidden), source.strides
        self.view.set_page(page, source.view)
        self.message.clear()
        self.setWindowTitle(panel.title)
        self.show()
        self.raise_()

    def save(self):
        path = save_page(self.args, self.view.page, view=self.view.view, hidden=self.view.hidden,
                         strides=self.view.strides)
        self.message.setText(f"Saved {path}")


class Window(QMainWindow):
    def __init__(self, args, tabs, play=False):
        super().__init__()
        self.args, self.pages, self.views = args, list(tabs.values()), {}
        self.setWindowTitle(f"{args.subject}  {args.task}")
        self.resize(1280, 820)
        self.detail = DetailWindow(args)
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self.step)

        self.tabs = QTabWidget()
        self.choice = QComboBox()
        self.choice.setMinimumWidth(170)
        self.choice_label = QLabel("Show")
        self.limbs = {}
        controls = QHBoxLayout()
        controls.addWidget(self.choice_label)
        controls.addWidget(self.choice)
        for side, line in self._limb_lines().items():
            box = QCheckBox(line.label)
            box.setIcon(swatch(line.color))
            box.setChecked(True)
            box.toggled.connect(self.apply_options)
            controls.addWidget(box)
            self.limbs[side] = box
        self.strides = QCheckBox("Single strides")
        self.strides.toggled.connect(self.apply_options)
        controls.addWidget(self.strides)
        controls.addStretch(1)
        self.play = self._button(controls, "Play", self.toggle_play)
        self._button(controls, "Zoom in", lambda: self.view.zoom(0.6))
        self._button(controls, "Zoom out", lambda: self.view.zoom(1 / 0.6))
        self._button(controls, "Reset view", self.reset)
        self._button(controls, "Save this view", self.save)
        self._button(controls, "Save all", self.save_all)

        for name in tabs:
            holder = QWidget()
            QVBoxLayout(holder).setContentsMargins(0, 0, 0, 0)
            self.tabs.addTab(holder, name)
        body = QWidget()
        box = QVBoxLayout(body)
        box.addLayout(controls)
        box.addWidget(self.tabs, 1)
        self.setCentralWidget(body)
        self.statusBar().showMessage("Hover to read values. Scroll to move along x. Click a panel to enlarge it.")
        self.tabs.currentChanged.connect(self.open_tab)
        self.choice.activated.connect(self.open_page)
        self.open_tab(0)
        if play:
            self.toggle_play()

    def _limb_lines(self):
        lines = {side: line for pages in self.pages for page in pages for panel in page.panels
                 for side, line in panel.lines.items() if side != "both"}
        return dict(sorted(lines.items(), key=lambda item: item[1].label != "Paretic"))

    @staticmethod
    def _button(layout, text, action):
        button = QPushButton(text)
        button.clicked.connect(lambda: action())
        layout.addWidget(button)
        return button

    @property
    def view(self):
        return self.views[self.tabs.currentIndex()]

    def open_tab(self, index):
        self.stop()
        pages = self.pages[index]
        if index not in self.views:  # drawn when first needed
            view = PageView(pages[0], lambda panel: self.detail.show_panel(panel, self.view))
            view.setFocusPolicy(Qt.StrongFocus)
            self.views[index] = view
            self.tabs.widget(index).layout().addWidget(view)
        self.choice.clear()
        self.choice.addItems([page.name for page in pages])
        self.choice.setCurrentIndex(next(i for i, p in enumerate(pages) if p is self.view.page))
        for widget in (self.choice, self.choice_label):
            widget.setVisible(len(pages) > 1)
        self._page_changed()

    def open_page(self, index):
        self.stop()
        page = self.pages[self.tabs.currentIndex()][index]
        keep = self.view.view if page.over_time and self.view.page.over_time else None
        self.view.set_page(page, keep)
        self._page_changed()

    def _page_changed(self):
        self.play.setVisible(self.view.page.over_time)
        self.strides.setVisible(not self.view.page.over_time)
        self.apply_options()

    def apply_options(self):
        self.stop()
        hidden = {side for side, box in self.limbs.items() if not box.isChecked()}
        if (hidden, self.strides.isChecked()) != (self.view.hidden, self.view.strides):
            self.view.set_options(hidden, self.strides.isChecked())

    def reset(self):
        self.stop()
        self.view.reset()

    def save(self):
        view = self.view
        path = save_page(self.args, view.page, f"{view.page.file_name}_view", view=view.view,
                         hidden=view.hidden, strides=view.strides)
        self.statusBar().showMessage(f"Saved {path} (and .pdf)")

    def save_all(self):
        self.stop()
        pages = [page for group in self.pages for page in group]
        for i, page in enumerate(pages, start=1):
            self.statusBar().showMessage(f"Saving figure {i} of {len(pages)} ...")
            QApplication.processEvents()
            path = save_page(self.args, page)
        self.statusBar().showMessage(f"Saved {len(pages)} figures (.png and .pdf) in {path.parent}")

    # ---- playback in real time
    def toggle_play(self):
        if self.timer.isActive():
            self.stop()
            return
        if not self.view.page.over_time:
            return
        self.play.setText("Stop")
        self.playing = self.view  # the tab may change while it plays
        self.play_from, self.clock = self.view.view[0], time.monotonic()
        self.timer.start()

    def step(self):
        now = self.play_from + time.monotonic() - self.clock
        if now >= self.playing.page.full_view[1]:
            self.stop()
        else:
            self.playing.reveal(now)

    def stop(self):
        if self.timer.isActive():
            self.timer.stop()
            self.play.setText("Play")
            self.playing.reveal(None)

    def closeEvent(self, event):
        self.timer.stop()
        self.detail.close()
        super().closeEvent(event)


def open_window(args, tabs, play=False):
    """Show the window and wait until it is closed."""
    app = QApplication.instance() or QApplication([])
    window = Window(args, tabs, play)
    window.show()
    window.raise_()  # in front of the terminal
    window.activateWindow()
    app.exec()
