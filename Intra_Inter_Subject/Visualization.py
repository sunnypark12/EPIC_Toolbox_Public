"""Plot averaged curves: one panel per variable, one line per limb."""

import matplotlib.pyplot as plt
import numpy as np

from EPIC_Core import Plotting
from EPIC_Core.Curves import ABLE_BODIED, NON_PARETIC, PARETIC

STYLE = {
    ABLE_BODIED: ("Able-bodied", Plotting.ABLE_BODIED),
    NON_PARETIC: ("Non-paretic", Plotting.NON_PARETIC),
    PARETIC: ("Paretic", Plotting.PARETIC),
}


def unit(variable):
    for ending, name in (("_moment", "N·m/kg"), ("_power", "W/kg"), ("_velocity", "deg/s")):
        if variable.endswith(ending):
            return name
    return "W/kg" if "_power" in variable else "deg"


def plot_average(groups, title, counted="subjects", n_cols=3):
    """`groups` comes from inter_subject / intra_subject."""
    variables = sorted({v for limb in groups.values() for v in limb})
    n_cols = min(n_cols, len(variables))
    n_rows = int(np.ceil(len(variables) / n_cols))
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(4.3 * n_cols, 3 * n_rows + 0.8),
                             squeeze=False, sharex=True, layout="constrained")
    legend = {}
    for ax, variable in zip(axes.flat, variables):
        name_shown, sign, directions = Plotting.describe(variable)
        for limb, (name, color) in STYLE.items():
            curve = groups.get(limb, {}).get(variable)
            if curve is None:
                continue
            x, mean, sd = curve["gait_percent"], sign * curve["mean"], curve["sd"]
            ax.fill_between(x, mean - sd, mean + sd, color=color, alpha=0.2, lw=0)
            ax.plot(x, mean, color=color, lw=2)
            legend.setdefault(name, []).append(curve["n"].iloc[0])
        ax.set_title(name_shown)
        if directions:
            ax.set_ylabel(Plotting.axis_label(unit(variable), directions))
    for ax in axes.flat[len(variables):]:
        ax.axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("Gait cycle (%)")
    handles = []
    for name, color in STYLE.values():
        if name in legend:
            low, high = min(legend[name]), max(legend[name])
            count = low if low == high else f"{low} to {high}"
            handles.append(plt.Line2D([], [], color=color, lw=2, label=f"{name} ({counted}: {count})"))
    fig.legend(handles=handles, title=title, loc="outside upper left", ncol=3, alignment="left",
               title_fontproperties={"size": 13, "weight": "bold"})
    return fig
