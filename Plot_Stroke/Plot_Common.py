"""Load one trial and draw it. Shared by the scripts in Plot_Stroke and Plot_AbleBodied.

A Page is one figure: a few panels, each with a line per limb. The window in Viewer.py
and the saved files are drawn by the same function, draw_page.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import EngFormatter

from EPIC_Core import Data, Gait, Plotting
from EPIC_Core.Data import MissingDataError
from EPIC_Core.Kinetics import joint_power
from EPIC_Core.Sync import align_wearable

SIGNALS = ["angle", "moment", "power", "grf", "insole", "imu", "emg"]
SIGNAL_NAMES = {"angle": "Angle", "moment": "Moment", "power": "Power", "grf": "Ground force",
                "insole": "Insole", "imu": "IMU", "emg": "EMG"}
PERCENT = np.linspace(0, 100, Gait.N_POINTS)
SIDE_NAMES = {"l": "left", "r": "right"}
FIRST_VIEW_S = 10.0  # time plots open on this many seconds
EMG_PER_PAGE = 4


@dataclass
class Line:
    label: str
    color: str
    x: np.ndarray
    y: np.ndarray  # the mean, if there are curves
    curves: np.ndarray = None  # single strides
    marks: list = field(default_factory=list)  # toe-off (%), or heel strikes (s)


@dataclass
class Panel:
    title: str
    ylabel: str
    lines: dict  # 'l', 'r' or 'both' (a signal that belongs to neither limb)


@dataclass
class Page:
    name: str
    file_name: str
    heading: str
    panels: list
    over_time: bool = False  # x is seconds instead of % of the gait cycle
    n_cols: int = 3

    @property
    def full_view(self):
        x = next(iter(self.panels[0].lines.values())).x
        return float(x[0]), float(x[-1])

    @property
    def first_view(self):
        start, end = self.full_view
        return (start, min(end, start + FIRST_VIEW_S)) if self.over_time else (start, end)


_notes = set()


def note(message):
    """Print a message once per run."""
    if message not in _notes:
        _notes.add(message)
        print(message)


def needs(what):
    note(f"Needs additional data: {what}")


# ----------------------------------------------------------------------------
# Command line
# ----------------------------------------------------------------------------
def parse_args(description, stroke=True, choose_signals=False):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--subject", default="ST04" if stroke else None, required=not stroke)
    parser.add_argument("--task", default="normal_walk_1_0-3" if stroke else None, required=not stroke)
    Data.add_data_root_argument(parser)
    parser.add_argument("--no-show", action="store_true", help="save the figures without opening a window")
    if choose_signals:
        parser.add_argument("--signal", nargs="+", choices=SIGNALS, default=SIGNALS,
                            help="signals to plot (default: all)")
    args = parser.parse_args()
    try:
        if args.task not in Data.list_tasks(args.subject, args.data_root):
            sys.exit(f"Needs additional data: no files for {args.subject}/{args.task} "
                     f"in {Data.data_root(args.data_root)}")
    except MissingDataError as error:
        sys.exit(f"Needs additional data: {error}")
    Plotting.start(args.no_show)
    return args


# ----------------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------------
@dataclass
class Strides:
    """Heel strikes, strides and toe-off of one limb."""

    events: np.ndarray = field(default_factory=lambda: np.array([]))
    strides: list = field(default_factory=list)
    toe_off: float = None
    estimated: bool = False


def find_strides(args):
    """{'l': Strides, 'r': Strides}, from forces or else from the hip moment."""
    trial = (args.subject, args.task)
    found = {"l": Strides(), "r": Strides()}
    if not Gait.is_walking(args.task):
        note(f"{args.task} has no gait cycle; use Plot_Individual_Sensor.py to see it over time")
        return found
    for side, name in SIDE_NAMES.items():
        result = found[side]
        try:
            grf = Data.load_signal(*trial, "grf", args.data_root)
            result.events = Gait.heel_strikes(grf, side)
            result.strides = Gait.strides(result.events)
            result.toe_off = Gait.toe_off_percent(grf, side, result.strides)
        except MissingDataError as force_error:
            try:
                result.events = Gait.heel_strikes_from_moments(
                    Data.load_signal(*trial, "moment", args.data_root), side)
            except MissingDataError as error:
                needs(f"{force_error}; {error}. Skipping {name}-limb curves")
                continue
            result.strides, result.estimated = Gait.strides(result.events), True
            needs(f"{force_error}. Estimating {name} heel strikes from the hip adduction "
                  "moment (up to about 0.1 s late)")
        if result.strides:
            print(f"Found {len(result.strides)} {name} strides")
        else:
            needs(f"no complete {name} strides in this trial")
    return found


def _load_moments(args):
    trial = (args.subject, args.task, args.data_root)
    try:
        return Data.load_moments(*trial), "N·m/kg"
    except MissingDataError as error:
        moments = Data.load_moments(*trial, per_kg=False)  # raises if it was not the body mass
        needs(f"{error}; moments stay in N·m and power in W")
        return moments, "N·m"


def _opensim_time(args):
    for signal in ("angle", "moment"):
        if Data.trial_file(args.subject, args.task, signal, args.data_root):
            return Data.load_signal(args.subject, args.task, signal, args.data_root)["time"]
    raise MissingDataError("angle file, to put the wearable sensors on the same clock")


def _imu_unit(df, column):
    """Units differ even within a file: ST04 feet are in g and deg/s, the rest in m/s² and rad/s."""
    sensor = column[:-1]
    size = np.sqrt((df[[c for c in df if c.startswith(sensor)]] ** 2).sum(axis=1))
    if "GYRO" in column:
        return f"Angular velocity ({'rad/s' if size.max() < 30 else 'deg/s'})"
    return f"Acceleration ({'g' if size.median() < 3 else 'm/s²'})"


def _units(signal, df, moment_unit):
    """Axis label of each column. Wearable exports differ in units between subjects."""
    if signal == "imu":
        return {c: _imu_unit(df, c) for c in df if c != "time"}
    if signal in ("grf", "insole"):
        cop = df[[c for c in df if "COP" in c]].abs().to_numpy()
        length = "cm" if cop.size and np.nanmax(cop) > 3 else "m"
        force = "Force (N)" if signal == "grf" else "Insole force (as recorded)"
        return {c: f"Position ({length})" if "COP" in c else force for c in df}
    label = {
        "angle": "Angle (deg)",
        "emg": "EMG (V)",
        "moment": f"Moment ({moment_unit})",
        "power": "Power (W/kg)" if moment_unit == "N·m/kg" else "Power (W)",
    }[signal]
    return dict.fromkeys(df, label)


def load_table(args, signal):
    """(table on the OpenSim clock, {column: unit label}) without unusable columns."""
    moment_unit = None
    if signal in ("moment", "power"):
        df, moment_unit = _load_moments(args)
        if signal == "power":
            df = joint_power(Data.load_signal(args.subject, args.task, "angle", args.data_root), df)
    else:
        df = Data.load_signal(args.subject, args.task, signal, args.data_root)
        if signal in ("imu", "insole"):
            df = align_wearable(df, _opensim_time(args))

    values = df.drop(columns="time")
    empty = [c for c in values if values[c].isna().all()]
    flat = [c for c in values if c not in empty and values[c].nunique() == 1]
    if empty:
        needs(f"{signal} has no samples for {', '.join(empty)}")
    if flat and signal == "emg":
        needs(f"EMG channels not recorded (same value in every sample): {', '.join(flat)}")
    elif flat:
        note(f"{signal}: skipping {', '.join(flat)} (same value in every sample)")
    df = df.drop(columns=empty + flat)
    if len(df.columns) < 2:
        raise MissingDataError(f"{args.subject}/{args.task} has no usable {signal} columns")
    return df, _units(signal, df, moment_unit)


def group_columns(df):
    """{variable: {'l': column, 'r': column} or {'both': column}}

    Sides are written as knee_angle_l, hip_flexion_l_moment or LShank_ACCX.
    """
    groups = {}
    for column in df.columns.drop("time"):
        infix = re.fullmatch(r"(.+)_([lr])(_.+)?", column)
        if infix:
            variable, side = infix[1] + (infix[3] or ""), infix[2]
        elif re.match(r"[LR][A-Z]", column):
            variable, side = column[1:], column[0].lower()
        else:
            variable, side = column, "both"
        groups.setdefault(variable, {})[side] = column
    return groups


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
def _cycle_lines(df, columns, sign, found, limbs):
    """Mean stride of each limb. A signal of neither limb uses the left heel strikes."""
    lines, gaps = {}, []
    for side, column in columns.items():
        limb = side if side != "both" else ("l" if found["l"].strides else "r")
        if not found[limb].strides:
            continue
        curves = sign * Gait.normalise_strides(df["time"], df[column], found[limb].strides)
        if not len(curves):
            gaps.append(column)
            continue
        if side == "both":
            label, color, marks = f"From {limbs.labels[limb].lower()} heel strike", Plotting.NEUTRAL, []
        else:
            label, color = limbs.labels[side], limbs.colors[side]
            marks = [] if found[side].toe_off is None else [found[side].toe_off]
        lines[side] = Line(label, color, PERCENT, curves.mean(axis=0), curves, marks)
    return lines, gaps


def _time_lines(df, columns, sign, found, limbs):
    time = df["time"].to_numpy(dtype=float)
    lines = {}
    for side, column in columns.items():
        values = sign * df[column].to_numpy(dtype=float)
        if side == "both":
            lines[side] = Line("", Plotting.NEUTRAL, time, values)
        else:
            lines[side] = Line(limbs.labels[side], limbs.colors[side], time, values,
                               marks=list(found[side].events))
    return lines, []


def _page_names(signal, variables):
    """{page name: [variables]}: few enough panels per page to read."""
    pages = {}
    for i, variable in enumerate(variables):
        if signal == "imu":
            name = Plotting.segment_name(variable)
        elif signal == "grf":
            name = "Center of pressure" if "COP" in variable else "Force"
        elif signal == "emg":
            first = i - i % EMG_PER_PAGE
            group = variables[first:first + EMG_PER_PAGE]
            name = group[0] if len(group) == 1 else f"{group[0]} to {group[-1]}"
        elif variable.startswith(("pelvis", "lumbar")):
            name = "Pelvis and trunk"
        else:
            name = "Legs" if signal in ("angle", "moment", "power") else SIGNAL_NAMES[signal]
        pages.setdefault(name, []).append(variable)
    return pages


def signal_pages(args, signal, found, limbs, over_time=False):
    """The pages of one signal, or [] with a message about what is missing."""
    try:
        df, units = load_table(args, signal)
    except MissingDataError as error:
        needs(f"{error}. Skipping {signal}")
        return []
    groups = group_columns(df)
    order = [*Plotting.JOINTS]
    variables = sorted(groups, key=lambda v: next((i for i, j in enumerate(order) if v.startswith(j.split("_angle")[0])), 99)) \
        if signal in ("angle", "moment", "power") else list(groups)
    make_lines = _time_lines if over_time else _cycle_lines
    named = _page_names(signal, variables)
    pages, gaps = [], []
    for name, members in named.items():
        panels = []
        for variable in members:
            title, sign, directions = Plotting.describe(variable)
            lines, missing = make_lines(df, dict(sorted(groups[variable].items())), sign, found, limbs)
            gaps += missing
            if lines:
                unit = units[next(iter(groups[variable].values()))]
                panels.append(Panel(title, Plotting.axis_label(unit, directions), lines))
        if not panels:
            continue
        heading = f"{args.subject}  {args.task}  ·  {SIGNAL_NAMES[signal]}"
        stem = f"{'time_series' if over_time else 'gait_cycles'}_{signal}"
        if len(named) > 1:
            heading += f", {name[0].lower() + name[1:] if signal not in ('emg', 'imu') else name}"
            stem += "_" + re.sub(r"\W+", "_", name.lower())
        if not over_time and any(f.estimated for f in found.values()):
            heading += "\nHeel strikes estimated from the hip moment"
        n_cols = 2 if len(panels) in (2, 4) else min(3, len(panels))
        pages.append(Page(name, stem, heading, panels, over_time, n_cols))
    if gaps:
        needs(f"{signal} has gaps in every stride of {', '.join(gaps)}")
    return pages


def heel_strike_pages(args, found, limbs):
    """Vertical force with the detected heel strikes, to check the detection by eye."""
    if not Gait.is_walking(args.task):
        return []
    try:
        grf = Data.load_signal(args.subject, args.task, "grf", args.data_root)
    except MissingDataError:
        return []
    panels = []
    for side in "lr":
        try:
            force = Gait.vertical_force(grf, side)
        except MissingDataError:
            continue
        line = Line(limbs.labels[side], limbs.colors[side], grf["time"].to_numpy(float), force,
                    marks=list(found[side].events))
        panels.append(Panel(f"{limbs.labels[side]}: {len(found[side].events)} heel strikes",
                            "Vertical force (N)", {side: line}))
    if not panels:
        return []
    return [Page("Heel strikes", "heel_strikes", f"{args.subject}  {args.task}  ·  Heel strikes",
                 panels, True, 1)]


# ----------------------------------------------------------------------------
# Drawing
# ----------------------------------------------------------------------------
@dataclass
class Drawn:
    """Artists of a drawn page, so that the window can hide, show and animate them."""

    axes: list
    lines: list = field(default_factory=list)  # (side, Line, artist)
    bands: list = field(default_factory=list)  # (side, artist)
    strides: list = field(default_factory=list)  # (side, artist)
    marks: list = field(default_factory=list)  # (side, artist)

    def update(self, hidden=(), strides=False):
        for side, artist in [(s, a) for s, _, a in self.lines] + self.bands + self.marks:
            artist.set_visible(side not in hidden)
        for side, artist in self.strides:
            artist.set_visible(strides and side not in hidden)

    def fit_y(self, start, end):
        """Fit the height of time plots to the visible part, so one spike cannot flatten it."""
        for ax in self.axes:
            visible = np.concatenate([line.y[(line.x >= start) & (line.x <= end)]
                                      for _, line, artist in self.lines if artist.axes is ax])
            visible = visible[np.isfinite(visible)]
            if len(visible):
                low, high = visible.min(), visible.max()
                room = (high - low) or abs(high) or 1
                ax.set_ylim(low - 0.12 * room, high + 0.06 * room)


def draw_page(fig, page, view=None, hidden=(), strides=False):
    """Draw a page on an empty figure. `view` is the visible x range."""
    n_rows = int(np.ceil(len(page.panels) / page.n_cols))
    fig.set_layout_engine("constrained", h_pad=0.08, w_pad=0.08, hspace=0.03, wspace=0.03)
    grid = fig.subplots(n_rows, page.n_cols, squeeze=False, sharex=True)
    drawn = Drawn(list(grid.flat[:len(page.panels)]))
    for ax in grid.flat[len(page.panels):]:
        ax.remove()
    for i, (ax, panel) in enumerate(zip(drawn.axes, page.panels)):
        _draw_panel(ax, panel, page, drawn)
        if i + page.n_cols >= len(page.panels):  # nothing below it
            ax.set_xlabel("Time (s)" if page.over_time else "Gait cycle (%)")
            ax.tick_params(labelbottom=True)
    drawn.axes[0].set_xlim(view or page.first_view)
    if strides:
        for ax in drawn.axes:
            ax.autoscale(axis="y")
    if page.over_time:
        drawn.fit_y(*(view or page.first_view))
    drawn.update(hidden, strides)

    _draw_legend(fig, page, hidden, strides)
    return drawn


def _draw_panel(ax, panel, page, drawn):
    ax.set_title(panel.title)
    ax.set_ylabel(panel.ylabel)
    if panel.ylabel == "EMG (V)":
        ax.yaxis.set_major_formatter(EngFormatter("V"))
        ax.set_ylabel("EMG")
    if any(np.nanmin(line.y) < 0 < np.nanmax(line.y) for line in panel.lines.values()):
        ax.axhline(0, color="#bbbbbb", lw=1, zorder=1)
    for side, line in panel.lines.items():
        if line.curves is not None:
            sd = line.curves.std(axis=0)
            drawn.bands.append((side, ax.fill_between(
                line.x, line.y - sd, line.y + sd, color=line.color, alpha=0.18, lw=0, zorder=2)))
        artist, = ax.plot(line.x, line.y, color=line.color, lw=1.4 if page.over_time else 2.2, zorder=3)
        drawn.lines.append((side, line, artist))
        for x in line.marks if not page.over_time else ():
            drawn.marks.append((side, ax.axvline(x, color=line.color, lw=1.2, ls="--", zorder=1.5)))
        if page.over_time and line.marks:
            # Little triangles on the bottom edge: left limb and right limb in their colours.
            artist, = ax.plot(line.marks, np.full(len(line.marks), 0.03), "^", color=line.color, ms=6, mec="white",
                              mew=0.6, transform=ax.get_xaxis_transform(), clip_on=True, zorder=4)
            drawn.marks.append((side, artist))
    ax.set_ylim(ax.get_ylim())  # single strides must not stretch the axis while hidden
    for side, line in panel.lines.items():
        for curve in line.curves if line.curves is not None else ():
            artist, = ax.plot(line.x, curve, color=line.color, lw=0.7, alpha=0.4, zorder=2)
            drawn.strides.append((side, artist))


def _draw_legend(fig, page, hidden, strides):
    handles, seen, marked = [], set(), False
    for panel in page.panels:
        for side, line in panel.lines.items():
            if side in seen or side in hidden:
                continue
            seen.add(side)
            marked |= bool(line.marks)
            if line.label:
                count = f" (n = {len(line.curves)})" if line.curves is not None else ""
                handles.append(Line2D([], [], color=line.color, lw=2.5, label=line.label + count))
    if not page.over_time:
        handles.append(plt.Rectangle((0, 0), 1, 1, color="#777777", alpha=0.3, lw=0, label="±1 SD"))
        if strides:
            handles.append(Line2D([], [], color="#777777", lw=0.8, label="single strides"))
    if marked:
        handles.append(Line2D([], [], color="#777777", marker="^", ls="", label="heel strike") if page.over_time
                       else Line2D([], [], color="#777777", ls="--", lw=1.2, label="toe-off"))
    handles.sort(key=lambda handle: not handle.get_label().startswith("Paretic"))
    fig.legend(handles=handles, loc="outside upper left", ncol=max(len(handles), 1), handlelength=1.6,
               columnspacing=1.6, title=page.heading, alignment="left",
               title_fontproperties={"size": 13, "weight": "bold"})


def figure_size(page):
    n_rows = int(np.ceil(len(page.panels) / page.n_cols))
    return (max(7.5, 4.2 * page.n_cols) if page.n_cols > 1 else 11, 2.7 * n_rows + 1.1)


def save_page(args, page, file_name=None, **options):
    """Save the page as PNG and PDF, without any buttons. Returns the path."""
    fig = plt.Figure(figsize=figure_size(page))
    draw_page(fig, page, **options)
    path = Data.output_path("plots", args.subject, args.task, f"{file_name or page.file_name}.png")
    Plotting.save(fig, path)
    return path


def show_or_save(args, tabs, play=False):
    """`tabs` is {tab name: [pages]}. Opens the window, or saves every page with --no-show."""
    tabs = {name: pages for name, pages in tabs.items() if pages}
    if not tabs:
        return
    if not args.no_show:
        try:
            from Plot_Stroke.Viewer import open_window
        except ImportError as error:
            print(f"The window needs Qt: pip install PySide6-Essentials ({error}). Saving the figures instead.")
        else:
            print("Opening the window", flush=True)
            open_window(args, tabs, play)
            return
    for pages in tabs.values():
        for page in pages:
            save_page(args, page)
