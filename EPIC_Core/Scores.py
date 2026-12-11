"""Clinical-style scores, each measured against a real able-bodied reference group.

If something needed is missing, a score has no value and lists what to add. It never
fills a gap with zero or a made-up number. These are research measures, not a
diagnosis.
"""

from dataclasses import dataclass, field

import numpy as np
from scipy import stats

from .Curves import ABLE_BODIED, ESTIMATED, NON_PARETIC, PARETIC, trial_curves
from .Data import MissingDataError, first_value, load_signal, subject_info
from .Gait import vertical_force

MIN_REFERENCE = 5  # the paper's able-bodied group


@dataclass
class ScoreResult:
    name: str
    value: float = None
    unit: str = ""
    decimals: int = 1
    details: dict = field(default_factory=dict)
    missing: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def __str__(self):
        shown = "NEEDS ADDITIONAL DATA" if self.value is None else f"{self.value:.{self.decimals}f}{self.unit}"
        lines = [f"{self.name}: {shown}"]
        lines += [f"  {k}: {v:.2f}" if isinstance(v, float) else f"  {k}: {v}"
                  for k, v in self.details.items()]
        lines += [f"  missing: {m}" for m in self.missing]
        lines += [f"  note: {n}" for n in self.notes]
        return "\n".join(lines)


def compare_to_reference(value, reference, worse=None):
    """Compare one person with a small reference group (Crawford & Howell 1998).

    Returns (z, share), where share is the proportion of the healthy population
    expected to be at least this far from the reference mean. With worse='higher',
    only values above the mean count as a deviation.
    """
    reference = np.asarray(reference, dtype=float)
    reference = reference[np.isfinite(reference)]
    n = len(reference)
    if n < MIN_REFERENCE:
        raise MissingDataError(f"reference values from {MIN_REFERENCE} able-bodied people (have {n})")
    sd = reference.std(ddof=1)
    if sd == 0:
        raise MissingDataError("reference values that differ between people (all are identical)")
    z = (value - reference.mean()) / sd
    if worse == "higher" and z <= 0:
        return z, 1.0
    return z, float(2 * stats.t.sf(abs(z) / np.sqrt(1 + 1 / n), n - 1))


# ---------------------------------------------------------------- GDI

GDI_VARIABLES = {
    "angle": ["hip_flexion", "hip_adduction", "hip_rotation", "knee_angle", "ankle_angle"],
    "moment": ["hip_flexion", "hip_adduction", "hip_rotation", "knee_angle", "ankle_angle",
               "subtalar_angle"],
}

# Without these three the index would not describe the gait pattern.
GDI_REQUIRED = ["hip_flexion", "knee_angle", "ankle_angle"]


def deviation_index(patient, controls):
    """GDI scaling (Schwartz & Rozumalski 2008): controls average 100 with SD 10.

    `patient` and each control are flattened mean strides. Each control is compared
    with the mean of the others, so no one is compared with themselves.
    """
    controls = np.asarray(controls, dtype=float)
    n = len(controls)
    if n < MIN_REFERENCE:
        raise MissingDataError(f"{MIN_REFERENCE} able-bodied subjects (have {n})")
    total = controls.sum(axis=0)
    distance = [np.linalg.norm(c - (total - c) / (n - 1)) for c in controls]
    log_controls = np.log(distance)
    log_patient = np.log(np.linalg.norm(np.asarray(patient) - total / n))
    return float(100 - 10 * (log_patient - log_controls.mean()) / log_controls.std(ddof=1))


def gait_deviation(subject, controls, task, signal="angle", root=None):
    """Deviation of each limb from the able-bodied mean stride, on the GDI scale.

    Uses the curves that this person and every able-bodied subject have, and lists the
    ones left out.
    """
    suffix = "_moment" if signal == "moment" else ""
    variables = [v + suffix for v in GDI_VARIABLES[signal]]
    required = {v + suffix for v in GDI_REQUIRED}
    kind = "joint angles" if signal == "angle" else "joint moments"
    result = ScoreResult(f"Gait deviation index, {kind} ({subject}, {task})")

    def usable(name, means):
        """This limb's curves, or None (with a message) if a required one is absent."""
        absent = sorted(required - set(means))
        if absent:
            result.missing.append(f"{name}: {', '.join(absent)}")
            return None
        return means

    reference, estimated = [], []
    for control in controls:
        try:
            curves = trial_curves(control, task, signal, root)
            estimated += [n for n in curves.notes if n.endswith(ESTIMATED)]
            means = usable(control, curves.means[ABLE_BODIED])
            if means:
                reference.append(means)
        except MissingDataError as error:
            result.missing.append(f"{control}: {error}")
    if len(reference) < MIN_REFERENCE:
        result.missing.append(
            f"{kind} for {task} from {MIN_REFERENCE} able-bodied subjects (have {len(reference)})"
        )
    limbs = {}
    try:
        curves = trial_curves(subject, task, signal, root)
        estimated += [n for n in curves.notes if n.endswith(ESTIMATED)]
        patient = curves.means
        for limb in (PARETIC, NON_PARETIC):
            means = usable(f"{subject} {limb} limb", patient.get(limb, {}))
            if means:
                limbs[limb] = means
    except MissingDataError as error:
        result.missing.append(f"{subject}: {error}")

    result.notes = [
        "able-bodied people average 100 with SD 10; lower means further from them",
        "main value is the paretic limb",
        "pelvis and foot progression are not in the dataset and are left out, "
        "so do not compare with published GDI values",
        *estimated,
    ]
    if limbs and len(reference) >= MIN_REFERENCE:
        people = [*reference, *limbs.values()]
        shared = [v for v in variables if all(v in means for means in people)]
        left_out = [v for v in variables if v not in shared]
        if left_out:
            result.notes.append(f"left out, not available for everyone: {', '.join(left_out)}")

        def vector(means):
            return np.concatenate([means[v][::2] for v in shared])  # 51 points each

        group = [vector(means) for means in reference]
        result.details = {limb: deviation_index(vector(m), group) for limb, m in limbs.items()}
        result.value = result.details.get(PARETIC)
    return result


# ---------------------------------------------------------------- MGS

# parameter: direction that counts as a deviation (None = both)
MGS_ASPECTS = {
    "Temporal": {
        "Step Time (sec)": None, "Stride Time (sec)": None, "Stance Time (sec)": None,
        "Swing Time (sec)": None, "Single Support Time (sec)": None,
        "Double Support Time (sec)": None,
    },
    "Amplitude": {
        "Step Length (cm)": None, "Stride Length (cm)": None, "Walking Speed (cm/sec)": None,
    },
    "Variability": {
        "Step Length SD (cm)": "higher", "Step Time SD (sec)": "higher",
        "Stride Length SD (cm)": "higher", "Stride Width SD (cm)": "higher",
    },
    "Symmetry": {
        "Step Length Symmetry": "higher", "Step Time Symmetry": "higher",
        "Stance Time Symmetry": "higher", "Swing Time Symmetry": "higher",
    },
}


def _mgs_value(aspect, parameters, name):
    value = parameters.get(name, np.nan)
    if aspect == "Symmetry":  # left/right ratio: 0.8 and 1.25 are equally asymmetric
        return abs(np.log(value)) if value > 0 else np.nan
    return value


def multifeature_gait_score(patient, reference):
    """Multifeature gait score, 0-10, from walkway parameters.

    `patient` is a dict of parameters and `reference` a list of such dicts, one per
    able-bodied person. Each parameter scores 10 x the share of healthy people who
    would be at least as far from the healthy average.
    """
    result = ScoreResult("Multifeature gait score", unit="/10")
    partial = {}
    for aspect, parameters in MGS_ASPECTS.items():
        shares = []
        for name, worse in parameters.items():
            value = _mgs_value(aspect, patient, name)
            if not np.isfinite(value):
                result.missing.append(f"{name} for this person")
                continue
            try:
                _, share = compare_to_reference(
                    value, [_mgs_value(aspect, r, name) for r in reference], worse
                )
                shares.append(share)
            except MissingDataError as error:
                result.missing.append(f"{name}: {error}")
        if len(shares) == len(parameters):
            partial[aspect] = 10 * float(np.mean(shares))
    if len(reference) < MIN_REFERENCE:
        result.missing = [
            f"walkway files from {MIN_REFERENCE} able-bodied people (have {len(reference)})"
        ]
    result.details = partial
    if len(partial) == len(MGS_ASPECTS):
        result.value = float(np.mean(list(partial.values())))
    result.notes = [
        "10 means exactly average; healthy people are spread over the range and average "
        "about 5 (Temporal, Amplitude) or 7.5 (Variability, Symmetry)",
    ]
    return result


# ---------------------------------------------------------------- Fall risk

FALL_CUTOFFS = {
    "Mini-BESTest": {
        "columns": ["Balance Score (MiniBEST)", "Mini-BESTest", "Mini-BESTest total"],
        "cutoff": 17.5,
        "unit": "/28",
        "source": "Tsang 2013, chronic stroke, as tabulated by Matsumoto 2024 "
                  "(sensitivity 64%, specificity 64%)",
    },
    "Walking speed": {
        "columns": ["Overground walking speed (m/s)", "Self-selected walking speed (m/s)"],
        "cutoff": 0.70,
        "unit": " m/s",
        "source": "Verghese 2009, adults aged 70+, not stroke (risk ratio 1.54; not "
                  "significant after adjustment)",
    },
}


def sway_speed(grf):
    """Mean centre-of-pressure speed over both feet in quiet standing (m/s)."""
    left, right = vertical_force(grf, "l"), vertical_force(grf, "r")
    total = left + right
    path = []
    for axis in "XZ":
        path.append((left * grf[f"LCOP{axis}"] + right * grf[f"RCOP{axis}"]) / total)
    time = grf["time"].to_numpy(dtype=float)
    steps = np.hypot(np.diff(path[0]), np.diff(path[1]))
    if not np.isfinite(steps).all() or (total < 100).any():
        raise MissingDataError("a standing trial with both feet on the force plates throughout")
    return float(steps.sum() / (time[-1] - time[0]))


def fall_indicators(subject, controls=(), standing_task=None, walkway=None,
                    walkway_reference=(), root=None):
    """Fall-risk indicators, one by one. There is deliberately no combined score:
    no validated weighting exists for these measures, and weights cannot be fitted
    without recorded falls.
    """
    result = ScoreResult(f"Fall-risk indicators ({subject})")
    flagged = assessed = 0
    info = subject_info(subject, root)
    for name, rule in FALL_CUTOFFS.items():
        value = first_value(info, rule["columns"])
        if value is None:
            result.missing.append(f"{name} (participant file)")
            continue
        below = float(value) < rule["cutoff"]
        flagged, assessed = flagged + below, assessed + 1
        state = "FLAG, below" if below else "no flag, not below"
        result.details[name] = f"{float(value):g}{rule['unit']}: {state} {rule['cutoff']:g}"
        result.notes.append(f"{name} cut-off: {rule['source']}")

    def against_reference(name, value, reference):
        nonlocal flagged, assessed
        z, share = compare_to_reference(value, reference, worse="higher")
        unusual = share < 0.05
        flagged, assessed = flagged + unusual, assessed + 1
        state = "FLAG, unusually high" if unusual else "no flag"
        result.details[name] = f"{value:.3g}: {state} (z = {z:.1f} against able-bodied)"

    try:
        if not walkway:
            raise MissingDataError("a walkway (GaitMat) file for this person")
        key = "Step Length SD (cm)"
        against_reference("Step length variability (cm)", walkway[key],
                          [r[key] for r in walkway_reference])
    except MissingDataError as error:
        result.missing.append(f"step length variability: {error}")
    try:
        if not standing_task:
            raise MissingDataError("a quiet-standing trial for this person and the reference group")
        reference = []
        for control in controls:
            try:
                reference.append(sway_speed(load_signal(control, standing_task, "grf", root)))
            except MissingDataError:
                continue
        against_reference("Standing sway (m/s)",
                          sway_speed(load_signal(subject, standing_task, "grf", root)), reference)
    except MissingDataError as error:
        result.missing.append(f"standing sway: {error}")

    total = len(FALL_CUTOFFS) + 2
    if assessed:
        result.value, result.decimals = float(flagged), 0
        result.unit = f" flagged of {assessed} assessed ({total - assessed} of {total} not assessed)"
    result.notes.append(
        "no flags does not mean low risk; none of these predicts falls well on its own"
    )
    return result
