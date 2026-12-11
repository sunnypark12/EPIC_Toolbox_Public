"""
Task grouping definitions for intra-subject analysis.

Defines logical groups of tasks that should be averaged together.
"""

from typing import Dict, List


# Predefined task groups for intra-subject analysis
TASK_GROUPS: Dict[str, List[str]] = {
    'normal_walk': [
        'normal_walk_1_0-3',
        'normal_walk_1_0-6',
        'normal_walk_1_0-9',
        'normal_walk_1_1-2',
        'normal_walk_1_shuffle'
    ],
    'sit_to_stand': [
        'sit_to_stand_1_short-arm',
        'sit_to_stand_1_short-noarm',
        'sit_to_stand_2_tall-noarm'
    ],
    'stairs': [
        'stairs_1_1_up',
        'stairs_1_2_down'
    ],
    'turn_and_step': [
        'turn_and_step_1_left-turn',
        'turn_and_step_1_right-turn'
    ]
}


def get_task_group_names() -> List[str]:
    """
    Get list of available task group names.
    
    Returns:
    - List of task group names
    """
    return list(TASK_GROUPS.keys())


def get_tasks_in_group(group_name: str) -> List[str]:
    """
    Get list of tasks in a specific group.
    
    Parameters:
    - group_name: Name of the task group
    
    Returns:
    - List of task names in the group
    """
    return TASK_GROUPS.get(group_name, [])


def expand_task_groups(group_names: List[str]) -> List[str]:
    """
    Expand task group names to individual task names.
    
    Parameters:
    - group_names: List of task group names (e.g., ['normal_walk', 'stairs'])
    
    Returns:
    - List of individual task names
    """
    tasks = []
    for group_name in group_names:
        if group_name in TASK_GROUPS:
            tasks.extend(TASK_GROUPS[group_name])
        else:
            # If not a group name, assume it's an individual task name
            tasks.append(group_name)
    return tasks


def get_available_task_groups(available_tasks: List[str]) -> Dict[str, List[str]]:
    """
    Get task groups that have at least one task available.
    
    Parameters:
    - available_tasks: List of tasks available for a subject
    
    Returns:
    - Dictionary mapping group name to list of available tasks in that group
    """
    available_groups = {}
    for group_name, group_tasks in TASK_GROUPS.items():
        available_in_group = [t for t in group_tasks if t in available_tasks]
        if available_in_group:
            available_groups[group_name] = available_in_group
    return available_groups
