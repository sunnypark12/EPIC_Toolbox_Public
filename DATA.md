# Data guide

Participant data is not part of the code repository. Put the dataset in
`Processed_Data/`, or point to it with `--data-root <folder>` or `EPIC_DATA_ROOT`.

```
Processed_Data/
  participants.csv                         one row per subject (see below)
  ST04/normal_walk_1_0-3/ST04_normal_walk_1_0-3_angle.csv
  <SUBJECT>/<TASK>/<SUBJECT>_<TASK>_<signal>.csv
```

Subjects starting with `ST` had a stroke; `AB` are able-bodied.

## participants.csv

First column: subject name. The tools use these columns when present:

| Column (any one of) | Needed for |
|---|---|
| `Weight (kg)`, `Mass (kg)` | per-kg moments and power, only when a file is in N·m |
| `Paretic side (L/R)`, `Affected side` | any paretic / non-paretic result |
| `Overground walking speed (m/s)`, `Self-selected walking speed (m/s)` | fall-risk indicators |
| `Balance Score (MiniBEST)`, `Mini-BESTest` | fall-risk indicators |

Template, then an example with made-up values (leave a cell empty if it is unknown):

```
Subject,Weight (kg),Paretic side (L/R),Overground walking speed (m/s),Balance Score (MiniBEST)
<SUBJECT>,<kg>,<L or R>,<m/s>,<0 to 28>

ST90,80,L,0.6,20
AB91,60,,,
```

Columns can be split over several CSV files in the data folder, for example a separate
clinical-score file, as long as the first column is the subject name.

`<SUBJECT>_subject_info.csv` in the subject or task folder also works. It may hold
identifying details such as the stroke onset date: do not publish it as it is.

## Signals

| File | Contents | Units in the paper |
|---|---|---|
| `angle` | joint angles; knee flexion is negative | deg |
| `velocity` | joint angular velocities | deg/s |
| `moment`, `moment_filt` | joint moments; ankle plantarflexion and hip extension are negative | N·m/kg |
| `power` | joint power; generation is positive | W/kg |
| `grf` | ground reaction force and centre of pressure per foot | N, m |
| `imu` | acceleration and angular velocity | m/s², deg/s |
| `insole` (or `insole_sim`) | centre of pressure and vertical force | m, N |
| `emg` | surface EMG | V |
| `activity_flag` | 1 while the labelled task is being performed | |

Figures that compare groups flip signs where needed to match the paper.

## Differences between files

Files from different exports do not all follow the table above. `python Check_Data.py`
lists every difference it finds. The tools handle these on loading:

- **Moments** in N·m are divided by body mass. The 6 Hz filter from the paper is always
  applied to `moment`; `moment_filt` is not used, because in some exports it is unfiltered.
- **Power** is recomputed from angles and moments.
- **IMU and insole clocks** can start at a different time from OpenSim. Samples are
  matched in order, and `Check_Data.py` measures the remaining delay.
- **Force plates** can have a higher sampling rate than joint data. Strides are always
  matched by time.

## Gait mat (walkway) data

Not part of the dataset. The multifeature gait score and the step-variability indicator
read your own PKMAS `.txt` exports, one folder per person. PKMAS exports contain the
person's name and test date, so do not publish them.

For another walkway system, make one CSV per person with the column names and the `Mean`,
`S.D.` and `Ratio` rows that `Average_Gait_Data.py` writes.
