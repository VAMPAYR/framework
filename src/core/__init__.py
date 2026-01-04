"""
E-S Framework: Core Package

Implements the E-S Projection Audit algorithm from the paper.
"""

from .audit_engine import ESProjectionAudit
from .stability_calculator import (
    StabilityCalculator,
    StochasticStabilityCalculator,
    PropertySpacePoint,
    AcceptanceRegion,
    DriftBound,
    DriftType
)
from .gap_analysis import GapAnalyzer, Gap, GapType

__all__ = [
    'ESProjectionAudit',
    'StabilityCalculator',
    'StochasticStabilityCalculator',
    'PropertySpacePoint',
    'AcceptanceRegion',
    'DriftBound',
    'DriftType',
    'GapAnalyzer',
    'Gap',
    'GapType',
]
