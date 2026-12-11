"""Colours, names and signs shared by every figure, so that they all match the paper."""

import os
import re
from collections import namedtuple
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from .Data import MissingDataError, paretic_side

PARETIC, NON_PARETIC = "#d62728", "#1b9e9e"  # red and teal, as in the paper
LEFT, RIGHT = "#2f5d9b", "#c98500"  # able-bodied limbs; red always means paretic
ABLE_BODIED, NEUTRAL, INK = "#696969", "#444444", "#222222"

Limbs = namedtuple("Limbs", "labels colors")

plt.rcParams.update({
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 9.5, "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999",
    "axes.grid": True, "axes.axisbelow": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
    "text.color": INK, "axes.labelcolor": INK, "legend.frameon": False, "lines.linewidth": 2,
    "pdf.fonttype": 42,  # editable text in the PDF files
})

# Joint: (title, sign and directions of the angle, sign and directions of the moment).
# The sign turns OpenSim's convention into the paper's; directions are (down, up).
JOINTS = {
    "hip_flexion": ("Hip flexion / extension", 1, ("extension", "flexion"), -1, ("flexion", "extension")),
    "hip_adduction": ("Hip adduction / abduction", 1, ("abduction", "adduction"), 1, ("abduction", "adduction")),
    "hip_rotation": ("Hip rotation", 1, ("external", "internal"), 1, ("external", "internal")),
    "knee_angle": ("Knee flexion / extension", -1, ("extension", "flexion"), 1, ("flexion", "extension")),
    "ankle_angle": ("Ankle plantar / dorsiflexion", 1, ("plantarflexion", "dorsiflexion"),
                    -1, ("dorsiflexion", "plantarflexion")),
    "subtalar_angle": ("Subtalar inversion / eversion", 1, ("eversion", "inversion"), 1, ("eversion", "inversion")),
}
NAMES = {
    "lumbar_extension": "Trunk extension", "lumbar_bending": "Trunk bending",
    "lumbar_rotation": "Trunk rotation", "ForceX": "Horizontal force, X",
    "ForceY_Vertical": "Vertical force", "ForceZ": "Horizontal force, Z",
    "VerticalF": "Vertical force", "ShearF_AP": "Shear force, front-back",
    "ShearF_ML": "Shear force, side to side", "COPX": "Center of pressure, X",
    "COPY_Vertical": "Center of pressure, vertical", "COPZ": "Center of pressure, Z",
    "COP_AP": "Center of pressure, front-back", "COP_ML": "Center of pressure, side to side",
    "TA": "Tibialis anterior", "RF": "Rectus femoris", "BF": "Biceps femoris",
    "GMED": "Gluteus medius", "GMAX": "Gluteus maximus", "MGAS": "Medial gastrocnemius",
    "VL": "Vastus lateralis", "GRAC": "Gracilis", "SOL": "Soleus", "ST": "Semitendinosus",
}
SEGMENTS = {"AThigh": "Front thigh", "PThigh": "Back thigh"}


def describe(variable):
    """(title, sign that matches the paper, (meaning of down, meaning of up) or None).

    `variable` is a column name without its side, such as knee_angle_moment.
    """
    match = re.fullmatch(r"(.+?)(_moment|_power|_velocity)?", variable)
    joint, kind = match[1], match[2]
    if joint in ("knee", "ankle", "subtalar"):  # power files say knee_power
        joint += "_angle"
    if joint in JOINTS:
        title, angle_sign, angle_ends, moment_sign, moment_ends = JOINTS[joint]
        if kind == "_moment":
            return title, moment_sign, moment_ends
        if kind == "_power":
            return title, 1, ("absorption", "generation")
        return title, angle_sign, angle_ends
    imu = re.fullmatch(r"(.+?)(?:_V)?_(ACC|GYRO)([XYZ])", variable)
    if imu:
        quantity = "acceleration" if imu[2] == "ACC" else "angular velocity"
        return f"{segment_name(variable)} {quantity}, {imu[3]}", 1, None
    return NAMES.get(joint, joint.replace("_", " ").capitalize() if "_" in joint else joint), 1, None


def segment_name(variable):
    """'Shank' from Shank_V_ACCX."""
    segment = re.sub(r"(_V)?_(ACC|GYRO)[XYZ]$", "", variable)
    return SEGMENTS.get(segment, segment)


def axis_label(text, directions=None):
    """Axis label with a second line saying what down and up mean."""
    return f"{text}\n← {directions[0]}    {directions[1]} →" if directions else text


def limb_style(subject, root=None):
    """Label and colour of the 'l' and 'r' limb: paretic / non-paretic, else left / right."""
    if subject.upper().startswith("ST"):
        try:
            paretic = paretic_side(subject, root)
            return Limbs({s: "Paretic" if s == paretic else "Non-paretic" for s in "lr"},
                         {s: PARETIC if s == paretic else NON_PARETIC for s in "lr"})
        except MissingDataError as error:
            print(f"Needs additional data: {error}; limbs are labelled Left and Right instead")
    return Limbs({"l": "Left", "r": "Right"}, {"l": LEFT, "r": RIGHT})


def start(no_show):
    """Choose how figures are shown. Qt, because matplotlib's own Mac windows can crash."""
    if no_show:
        matplotlib.use("Agg")
    elif not os.environ.get("MPLBACKEND"):
        try:
            matplotlib.use("QtAgg")
        except ImportError:
            print("Windows work best with Qt: pip install PySide6-Essentials")


def save(fig, path, dpi=200):
    """Save as PNG (for slides and the web) and PDF (for papers)."""
    path = Path(path).with_suffix(".png")
    fig.savefig(path, dpi=dpi)
    fig.savefig(path.with_suffix(".pdf"))
    print(f"Saved {path} (and .pdf)")
