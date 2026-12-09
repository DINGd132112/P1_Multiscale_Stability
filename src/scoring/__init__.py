"""Paper 1 scoring layers (marginal / conditional-response / relational) and fusion.

Every scorer declares its **level** so that the three-level decomposition can never be silently
collapsed: `marginal`, `conditional`, `relational`.  Scorers are label-free by construction: their
public API has no label argument, and they are fitted on the Fit split only.
"""
from .base import ScoreProvider
from .conditional import ConditionalResidualScorer
from .fusion import RankFusion
from .marginal import UnivariateARScorer, ZScoreScorer
from .relational import RelationalStructureScorer
from .thresholds import calibrate_bundle, threshold_at_fpr_linear

__all__ = [
    "ScoreProvider",
    "ZScoreScorer",
    "UnivariateARScorer",
    "ConditionalResidualScorer",
    "RelationalStructureScorer",
    "RankFusion",
    "threshold_at_fpr_linear",
    "calibrate_bundle",
]
