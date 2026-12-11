# Averages across people or tasks

| Goal | Command |
|---|---|
| One task, many people | `python Intra_Inter_Subject/Main.py --mode inter --subjects ST01 ST20 --task normal_walk_1_0-3 --sensor moment` |
| One person, many tasks | `python Intra_Inter_Subject/Main.py --mode intra --subject ST04 --tasks normal_walk --sensor angle` |
| Answer questions instead | `python Intra_Inter_Subject/Run_Analysis.py` |

Each stride is stretched to 0-100% of the gait cycle, averaged within a person (or
task), then averaged across people (or tasks). Left and right limbs are mapped to
paretic and non-paretic from the participant file; a stroke subject whose paretic side
is unknown is left out and reported. Only trials with at least three strides per limb
can be used. Figures are saved in `Outputs/averages/`.

`Task_Groups.py` defines group names such as `normal_walk`.
