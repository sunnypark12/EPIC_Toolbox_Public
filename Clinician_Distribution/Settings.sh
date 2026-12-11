# The only file you need to edit. Change the text between the quotes and save.
# Write folders as full paths, or as paths starting from the toolbox folder.

# Folder with the dataset. Leave empty to use Processed_Data inside the toolbox.
DATA_FOLDER=""

# Person and task to look at. These are folder names in the dataset.
SUBJECT="ST04"
TASK="normal_walk_1_0-3"

# For averages across people: first and last person.
FIRST_SUBJECT="ST01"
LAST_SUBJECT="ST20"

# Signal for averages: angle, moment, power, grf, imu, insole or emg.
SIGNAL="angle"

# Your own gait mat (walkway) data, for Calculate_MGS.sh and Assess_Fall_Risk.sh.
# WALKWAY_PATIENT: a folder with the patient's PKMAS .txt exports.
# WALKWAY_HEALTHY: a folder that holds one such folder per healthy person (5 or more).
WALKWAY_PATIENT=""
WALKWAY_HEALTHY=""
