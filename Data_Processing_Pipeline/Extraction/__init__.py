"""
Feature extraction: joint moments from inverse dynamics and gait mat parameters.

Author: Sunho Park
"""

from .ID_Feature_Extractor import IDFeatureExtractor
from .Gait_Mat_Feature_Extractor import GaitMatFeatureExtractor

__all__ = ["IDFeatureExtractor", "GaitMatFeatureExtractor"]
