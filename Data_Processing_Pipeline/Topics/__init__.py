"""
Operations on trial tables: segment into gait cycles, interpolate, cut, normalize, average.

Author: Sunho Park
"""

from .Segment import segment_gait_cycles, plot_segmented_gait_cycles
from .Interpolate import interpolate_data
from .Cut import cut
from .Normalize import normalize
from .Find_Times import findTimes
from .Average import average
from .Channels import channels
from .Consolidate import consolidate

__all__ = ["segment_gait_cycles", "plot_segmented_gait_cycles", "interpolate_data",
           "cut", "normalize", "findTimes", "average", "channels", "consolidate"]
