"""retention-uplift: who to keep, not who will leave.

The public API is the learners and the evaluation arithmetic, re-exported here.
Everything else in the package (simulation, report, brief, model card) is the
case study that produced the published numbers, not a promised interface.
See docs/api.md for the contract and docs/quickstart.md for a five-minute run.
"""

from .analysis import diff_ci
from .compare import compare_methods
from .economics import break_even_effect, ipw_net_value, net_value
from .evaluate import cross_fit, folds, ipw_exits, ipw_prevented, qini, qini_coefficient, treat_top
from .learners import RiskModel, RiskTimesResponse, SegmentLearner, TLearner, UpliftForest, XLearner
from .public_trial import holm

__version__ = "0.4.0"

__all__ = [
    "RiskModel",
    "RiskTimesResponse",
    "SegmentLearner",
    "TLearner",
    "UpliftForest",
    "XLearner",
    "__version__",
    "break_even_effect",
    "compare_methods",
    "cross_fit",
    "diff_ci",
    "folds",
    "holm",
    "ipw_exits",
    "ipw_net_value",
    "ipw_prevented",
    "net_value",
    "qini",
    "qini_coefficient",
    "treat_top",
]
