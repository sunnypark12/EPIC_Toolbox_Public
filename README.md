# EPIC Toolbox

Python tools for a multimodal dataset of walking and daily activities after stroke:
joint angles, moments and power, ground reaction forces, IMUs, pressure insoles and EMG,
with able-bodied and stroke participants.

**For research only. This is not a medical device, and its scores are not a diagnosis.**

## Install

Needs Python 3.12 or newer.

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Try it without any data

```bash
python Examples/Run_All.py          # add --show to open every window
```

This makes a synthetic dataset in `Synthetic_Data/`, runs every tool on it and saves the
figures in `Outputs/`. To run one tool yourself, add `--data-root Synthetic_Data`:

```bash
python Visualization/Comparison.py --data-root Synthetic_Data --task normal_walk_1_0-6
```

To test the tools on one of your own subjects (the data folder is only read):

```bash
python Examples/Run_All.py --subject ST01 --task normal_walk_1_1-2
```

**Clinicians:** see [Clinician_Distribution/START_HERE.txt](Clinician_Distribution/START_HERE.txt)
for ready-made commands with one settings file.

## Use your data

Put the dataset in `Processed_Data/`, or add `--data-root <folder>` to any command that
reads trials. [DATA.md](DATA.md) describes the layout, units and `participants.csv`.
**Start with the data check:**

```bash
python Check_Data.py
```

It reports missing files, wrong units, sampling rates, and whether the IMUs are in sync
with OpenSim.

Results go to `Outputs/`, figures as PNG and PDF. Add `--no-show` to plotting commands to
save without opening a window, and `--help` to any command for its options. When something is
missing, the tools say what to add instead of guessing.

## Folders

| Folder | Contents |
|---|---|
| `Analysis_Modules/` | clinical-style scores, joint power and work |
| `Visualization/` | able-bodied and stroke comparison, 3D stick figure |
| `Plot_Stroke/`, `Plot_AbleBodied/` | plots of one trial |
| `Intra_Inter_Subject/` | averages across people or tasks |
| `Data_Processing_Pipeline/` | reusable functions: segment, cut, average, extract features |
| `Utilities/` | file converters |
| `EPIC_Core/` | calculations shared by all of the above |
| `Clinician_Distribution/` | ready-made commands for clinicians |
| `Examples/`, `Tests/` | synthetic data, run-everything script, automatic tests |

## Compare groups and limbs

| Goal | Command |
|---|---|
| Able-bodied, paretic and non-paretic in one figure | `python Visualization/Comparison.py --task normal_walk_1_0-3` (everyone in the dataset; add `--stroke ST04` for one person) |
| Average one task across people | `python Intra_Inter_Subject/Main.py --mode inter --subjects ST01 ST20 --task normal_walk_1_0-3 --sensor moment` |
| Average tasks for one person | `python Intra_Inter_Subject/Main.py --mode intra --subject ST04 --sensor angle` |
| The same, answering questions | `python Intra_Inter_Subject/Run_Analysis.py` |

## Clinical-style scores

| Score | Command | Needs |
|---|---|---|
| Gait deviation index, joint angles | `python Analysis_Modules/Biomechanics/GDI_Calculator.py --subject ST04 --task normal_walk_1_0-3` | the same task from 5 able-bodied subjects |
| Gait deviation index, joint moments | `python Analysis_Modules/Biomechanics/Modified_GDI.py --subject ST04 --task normal_walk_1_0-3` | the same, plus body mass if moments are in N·m |
| Multifeature gait score (MGS) | `python Analysis_Modules/Biomechanics/Modified_MGS_AB.py --subject-file patient --reference-files healthy/person1 healthy/person2 ...` | your own gait mat (PKMAS) exports: one folder per person, 5 able-bodied people |
| Fall-risk indicators | `python Analysis_Modules/Fall_Risk/Fall_Risk_Assessment.py --subject ST04` | Mini-BESTest, walking speed; optional walkway and standing trials |

How to read them:

- **Gait deviation index:** able-bodied people average 100 with a standard deviation of
  10, and lower is further from them. It uses the scaling of Schwartz & Rozumalski (2008)
  but only the hip, knee and ankle curves in this dataset (the moment version adds subtalar)
  and this reference group, so it cannot be compared with published GDI values.
- **MGS:** 10 means exactly average. Each item is 10 times the share of healthy people
  expected to be at least as far from average (Crawford & Howell 1998), so a typical
  healthy person scores about 5 on timing and amplitude and 7.5 on variability and symmetry.
- **Fall risk:** each indicator is reported separately against a published cut-off or the
  able-bodied group. There is no combined score, because no validated weighting exists.
  No flags does not mean low risk.

## Joint power and work

| Goal | Command |
|---|---|
| Power, paretic and non-paretic | `python Analysis_Modules/Joint_Power/Power_ST.py --subject ST04 --task normal_walk_1_0-3` |
| Power, able-bodied | `python Analysis_Modules/Joint_Power/Power_AB.py --subject AB02 --task normal_walk_1_0-3` |
| Positive, negative and net work per stride | `python Analysis_Modules/Joint_Power/Joint_Work.py --subject ST04 --task normal_walk_1_0-3` |

## Plots of one trial

`Plot_Stroke/` labels the limbs paretic (red) and non-paretic (teal); `Plot_AbleBodied/` has
the same scripts with left (blue) and right (amber). All take `--subject` and `--task`.

| Script | Shows |
|---|---|
| `Plot_All_Sensors.py` | every signal over the gait cycle: mean, ±1 SD and toe-off |
| `Plot_Individual_Sensor.py` | every signal over time, with heel strikes |
| `Plot_Individual_Sensor_Animated.py` | the same, playing in real time |
| `Plot_Stroke/Plot_Moment.py` | joint moments only |
| `Visualization/Gait_Visualization_3D.py` | stick figure from joint angles |

They open one window with a tab per signal. Hover to read both limbs and their difference,
scroll or zoom along x, click a panel to enlarge it, and use the checkboxes to hide a limb or
show single strides. **Save this view** and **Save all** write PNG and PDF files; `--no-show`
saves every figure without opening the window.

Figures use the paper's signs: flexion and dorsiflexion angles point up, and so do extension
and plantarflexion moments. Data files keep OpenSim's signs.

## Convert files

| Script | Does |
|---|---|
| `Utilities/STO_to_CSV.py` | OpenSim `.sto` / `.mot` to CSV |
| `Utilities/C3D_Converter.py` | analog channels of a C3D file to CSV (needs `ezc3d`) |
| `Utilities/Hz_Converter.py` | downsample with an anti-alias filter |
| `Data_Processing_Pipeline/Extraction/Average_Gait_Data.py` | average PKMAS walkway exports |

Converters never overwrite their input.

## Pipeline functions

`Data_Processing_Pipeline/Topics/` has `segment_gait_cycles`, `cut`, `findTimes`,
`interpolate_data`, `normalize`, `average`, `channels` and `consolidate` for your own
scripts. `python Data_Processing_Pipeline/Topics/Main.py` shows them on one trial, and
`python Data_Processing_Pipeline/Extraction/ID_Feature_Extractor.py --subject ST04 --task normal_walk_1_0-3`
gives the peak joint moments.

## How results are calculated

- Moments are filtered with a fifth-order zero-lag Butterworth filter at 6 Hz.
- Power is joint moment times joint angular velocity from OpenSim angles.
- A stride runs from one heel strike to the next of the same foot, found where vertical
  force rises through 50 N. The paper used kinematic events, so stride times can differ
  slightly. Without force data, strides are estimated from hip moments and marked as such.
- Strides are averaged within each person first, then across people.

The shared calculations are in `EPIC_Core/`.

## Tests

```bash
pip install pytest ezc3d
python -m pytest Tests
```

They run on synthetic data; checks against real trials are skipped when
`Processed_Data/` is absent.

## Cite

Please cite both the toolbox and the dataset paper.

**Toolbox:** Park S. *EPIC Toolbox*, version 1.0.0. https://github.com/sunnypark12/EPIC_Toolbox_Public

**Paper:** Park D, Mhaskar Y, Ghonasgi K, Song H, Park S, Choi J, Kesar T, Sawicki G, Harvey T,
Herrin K, Young A. *A multimodal lower-limb biomechanics and wearable-sensor dataset of stroke
survivors performing activities of daily living, with clinical assessments and machine-learning
benchmarks.*

## License

The code is under the [MIT License](LICENSE). The dataset is separate and has its own terms.
