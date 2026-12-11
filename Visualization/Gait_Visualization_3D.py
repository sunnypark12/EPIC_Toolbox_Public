"""
3D stick figure of a processed trial, built from its joint angles.

    python Visualization/Gait_Visualization_3D.py --subject ST04 --task normal_walk_1_0-3

Saves one stride as a picture, then opens a window with a time slider and play button.

Processed trials hold joint angles but no marker positions. The figure therefore uses
standard body proportions (Drillis & Contini) and lengths are in body heights: posture
is measured, size and travel through the lab are not. Each frame is placed with its
lowest point on the floor.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.widgets import Button, Slider
from scipy.spatial.transform import Rotation

from EPIC_Core import Gait, Plotting
from EPIC_Core.Data import (
    MissingDataError, add_data_root_argument, load_signal, output_path,
)
from EPIC_Core.Signals import sampling_rate

# Offsets from the joint above, in body heights: x forward, y up, z right (OpenSim axes).
HALF_PELVIS = 0.0955
THIGH = [0, -0.245, 0]
SHANK = [0, -0.246, 0]
HEEL = [-0.040, -0.039, 0]
TOE = [0.112, -0.039, 0]
TRUNK = [0, 0.288, 0]
HEAD = [0, 0.182, 0]

CHAINS = {
    "body": [["head", "neck", "pelvis"], ["hip_l", "pelvis", "hip_r"]],
    "l": [["hip_l", "knee_l", "ankle_l", "heel_l", "toe_l", "ankle_l"]],
    "r": [["hip_r", "knee_r", "ankle_r", "heel_r", "toe_r", "ankle_r"]],
}


def joint_positions(angles):
    """{joint: array (frames, 3)} from OpenSim gait2354 angles in degrees.

    The knee and ankle are hinges about the side-to-side axis and the subtalar angle is
    not drawn. Pelvis and lumbar angles that are not in the file count as zero.
    """
    zero = np.zeros(len(angles))

    def angle(name):
        return angles[name].to_numpy(dtype=float) if name in angles else zero

    def ball(flexion, adduction, rotation, mirror=1):
        rotation_angles = np.c_[flexion, mirror * adduction, mirror * rotation]
        invalid = ~np.isfinite(rotation_angles).all(axis=1)
        matrix = Rotation.from_euler("ZXY", np.nan_to_num(rotation_angles), degrees=True).as_matrix()
        matrix[invalid] = np.nan
        return matrix

    # The mean heading is removed so that the person always faces along x.
    heading = np.unwrap(angle("pelvis_rotation"), period=360)
    pelvis = ball(angle("pelvis_tilt"), angle("pelvis_list"), heading - np.nanmean(heading))
    trunk = pelvis @ ball(
        angle("lumbar_extension"), angle("lumbar_bending"), angle("lumbar_rotation")
    )
    points = {"pelvis": np.zeros((len(angles), 3))}
    points["neck"] = trunk @ TRUNK
    points["head"] = points["neck"] + trunk @ HEAD
    for side, mirror in (("r", 1), ("l", -1)):
        thigh = pelvis @ ball(
            angle(f"hip_flexion_{side}"), angle(f"hip_adduction_{side}"),
            angle(f"hip_rotation_{side}"), mirror,
        )
        shank = thigh @ ball(angle(f"knee_angle_{side}"), zero, zero)
        foot = shank @ ball(angle(f"ankle_angle_{side}"), zero, zero)
        points[f"hip_{side}"] = pelvis @ [0, 0, mirror * HALF_PELVIS]
        points[f"knee_{side}"] = points[f"hip_{side}"] + thigh @ THIGH
        points[f"ankle_{side}"] = points[f"knee_{side}"] + shank @ SHANK
        points[f"heel_{side}"] = points[f"ankle_{side}"] + foot @ HEEL
        points[f"toe_{side}"] = points[f"ankle_{side}"] + foot @ TOE
    lowest = np.nanmin([p[:, 1] for p in points.values()], axis=0)
    for p in points.values():
        p[:, 1] -= lowest
    return points


class GaitVisualization3D:
    """Draws joint_positions() as a still of one stride or as an interactive window."""

    def __init__(self, time, points, limbs):
        """`limbs` has the labels and colours of the legs, from EPIC_Core.Plotting.limb_style."""
        self.labels, self.colors = limbs.labels, {**limbs.colors, "body": "0.25"}
        self.time = np.asarray(time, dtype=float)
        self.points = points

    def _segments(self, frame):
        """(colour key, x, y, z to plot) per chain; the plot's vertical axis is OpenSim's y."""
        for key, chains in CHAINS.items():
            for chain in chains:
                xyz = np.array([self.points[name][frame] for name in chain])
                yield key, xyz[:, 0], -xyz[:, 2], xyz[:, 1]

    def plot_stride(self, start, end, title, frames=8):
        """The figure at evenly spaced moments of one stride, side by side."""
        fig, axes = plt.subplots(1, frames, figsize=(2 * frames, 3.6), subplot_kw={"projection": "3d"})
        for ax, percent in zip(axes, np.linspace(0, 100, frames)):
            moment = start + (end - start) * percent / 100
            frame = int(np.argmin(np.abs(self.time - moment)))
            for key, x, y, z in self._segments(frame):
                ax.plot(x, y, z, color=self.colors[key], lw=2.5, solid_capstyle="round")
            ax.plot(*[[v] for v in self._head(frame)], "o", color=self.colors["body"], ms=11)
            self._style(ax)
            ax.set_axis_off()
            ax.text2D(0.5, -0.2, f"{percent:.0f}%", transform=ax.transAxes, ha="center")
        self._legend(fig)
        fig.suptitle(title)
        fig.subplots_adjust(left=0, right=1, bottom=0.12, top=0.95, wspace=0)
        return fig

    def _legend(self, fig):
        handles = [plt.Line2D([], [], color=self.colors[k], lw=2.5, label=self.labels[k]) for k in "lr"]
        fig.legend(handles=handles, loc="upper right", ncol=2)

    def _head(self, frame):
        x, y, z = self.points["head"][frame]
        return x, -z, y

    @staticmethod
    def _style(ax, zoom=1.3):
        ax.set(xlim=(-0.4, 0.4), ylim=(-0.3, 0.3), zlim=(0, 1.05))
        ax.set_box_aspect((0.8, 0.6, 1.05), zoom=zoom)
        ax.view_init(elev=10, azim=-65)

    def create_visualization(self, title):
        """Window with a time slider and a play button."""
        fig = plt.figure(figsize=(8, 8))
        ax = fig.add_axes([0, 0.1, 1, 0.85], projection="3d")
        self._style(ax, zoom=1)
        ax.set_xlabel("Forward", labelpad=-10)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_zlabel("Height (body heights)")
        ax.set_title(title)
        lines = [ax.plot(x, y, z, "o-", color=self.colors[key], lw=3, ms=4)[0]
                 for key, x, y, z in self._segments(0)]
        head, = ax.plot(*[[v] for v in self._head(0)], "o", color=self.colors["body"], ms=18)

        self._legend(fig)

        self.slider = Slider(fig.add_axes([0.2, 0.04, 0.5, 0.03]), "Time (s)",
                             self.time[0], self.time[-1], valinit=self.time[0])
        self.button = Button(fig.add_axes([0.82, 0.035, 0.1, 0.04]), "Play")
        self.playing = False
        interval_ms = 40
        self.timer = fig.canvas.new_timer(interval=interval_ms)

        def draw(moment):
            frame = int(np.argmin(np.abs(self.time - moment)))
            for line, (_, x, y, z) in zip(lines, self._segments(frame)):
                line.set_data_3d(x, y, z)
            head.set_data_3d(*[[v] for v in self._head(frame)])
            fig.canvas.draw_idle()

        def step():
            moment = self.slider.val + interval_ms / 1000
            self.slider.set_val(moment if moment <= self.time[-1] else self.time[0])

        def toggle(_event):
            self.playing = not self.playing
            self.button.label.set_text("Pause" if self.playing else "Play")
            self.timer.start() if self.playing else self.timer.stop()
            fig.canvas.draw_idle()

        self.timer.add_callback(step)
        self.slider.on_changed(draw)
        self.button.on_clicked(toggle)
        return fig


def find_stride(args):
    """A stride from the middle of the trial, found with the force plates."""
    grf = load_signal(args.subject, args.task, "grf", args.data_root)
    for side, name in (("l", "left"), ("r", "right")):
        try:
            strides = Gait.strides(Gait.heel_strikes(grf, side))
        except MissingDataError:
            continue
        if strides:
            return name, strides[len(strides) // 2]
    raise MissingDataError("at least one complete stride with vertical force")


def run(args):
    angles = load_signal(args.subject, args.task, "angle", args.data_root)
    needed = [f"{j}_{s}" for j in ("hip_flexion", "knee_angle", "ankle_angle") for s in "lr"]
    empty = [c for c in needed if c not in angles or not np.isfinite(angles[c]).any()]
    if empty:
        raise MissingDataError(f"joint angles {', '.join(empty)}")
    if "pelvis_tilt" not in angles:
        print("No pelvis or trunk angles in this trial: both are drawn upright")

    viewer = GaitVisualization3D(angles["time"], joint_positions(angles),
                                 Plotting.limb_style(args.subject, args.data_root))
    print(f"{len(angles)} frames at {sampling_rate(angles['time']):.0f} Hz")
    try:
        side, (start, end) = find_stride(args)
        title = f"{args.subject} {args.task}: one {side} stride, {start:.2f} to {end:.2f} s"
        fig = viewer.plot_stride(start, end, title)
        path = output_path("gait_3d", f"{args.subject}_{args.task}_stride.png")
        Plotting.save(fig, path)
    except MissingDataError as error:
        print(f"Needs additional data: {error}; no picture of a stride was saved")
    if not args.no_show:
        viewer.create_visualization(f"{args.subject} {args.task}")
        plt.show()


def main():
    parser = argparse.ArgumentParser(description="3D stick figure from joint angles.")
    parser.add_argument("--subject", default="ST04", help="default: ST04")
    parser.add_argument("--task", default="normal_walk_1_0-3", help="default: normal_walk_1_0-3")
    add_data_root_argument(parser)
    parser.add_argument("--no-show", action="store_true", help="save the picture without opening the window")
    args = parser.parse_args()
    Plotting.start(args.no_show)
    try:
        run(args)
    except MissingDataError as error:
        print(f"Needs additional data: {error}")


if __name__ == "__main__":
    main()
