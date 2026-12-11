"""Inter- and intra-subject averages of stride-normalised curves."""

from EPIC_Core.Curves import average, trial_curves
from EPIC_Core.Data import MissingDataError


def _collect(trials, signal, root):
    """Curves for each (subject, task); returns (curves, messages about missing data)."""
    curves, messages = [], []
    for subject, task in trials:
        try:
            curve = trial_curves(subject, task, signal, root)
            curves.append(curve)
            messages += curve.notes
        except MissingDataError as error:
            messages.append(f"{subject}/{task}: {error}")
    if not curves:
        raise MissingDataError("; ".join(messages) or "no trials were selected")
    return curves, messages


def inter_subject(subjects, task, signal, root=None):
    """Mean stride of each person, then the mean across people, per limb."""
    curves, messages = _collect([(s, task) for s in subjects], signal, root)
    return average(curves), messages


def intra_subject(subject, tasks, signal, root=None):
    """Mean stride of each task, then the mean across one person's tasks, per limb."""
    curves, messages = _collect([(subject, t) for t in tasks], signal, root)
    return average(curves), messages
