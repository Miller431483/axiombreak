"""
Core types and diff classification logic.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any, List


class ExecutionStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"


class DifferentialVerdict(str, Enum):
    """
    Classifies the result of running a test against two branches:

    Base Status | Head Status  | Verdict           | What it means
    ------------|--------------|-------------------|--------------------
    PASS        | FAIL / ERROR | REGRESSION_PROVEN | PR broke something
    FAIL / ERROR| PASS         | BUGFIX_VERIFIED   | PR fixed a bug
    PASS        | PASS         | NEUTRAL_PASS      | No change observed
    FAIL / ERROR| FAIL / ERROR | INCOMPATIBLE_TEST | Test is broken / irrelevant
    TIMEOUT     | ANY          | TIMEOUT_EXCEEDED  | Ran out of time
    """
    REGRESSION_PROVEN = "REGRESSION_PROVEN"
    BUGFIX_VERIFIED = "BUGFIX_VERIFIED"
    NEUTRAL_PASS = "NEUTRAL_PASS"
    INCOMPATIBLE_TEST = "INCOMPATIBLE_TEST"
    TIMEOUT_EXCEEDED = "TIMEOUT_EXCEEDED"


@dataclass
class ExecutionOutcome:
    """Result of running a test in an isolated subprocess."""
    status: ExecutionStatus
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    execution_time_ms: float = 0.0
    exception_type: Optional[str] = None
    failure_message: Optional[str] = None


@dataclass
class CandidateInvariant:
    """A hypothesized property we want to test against."""
    invariant_id: str
    target_function: str
    target_file: str
    category: str  # boundary, null_safety, type_coercion, idempotency, exception_guard
    description: str
    hypothesis_code: str
    confidence: float = 0.8


@dataclass
class ProofArtifact:
    """
    Bundles together a synthesized test, its execution results on both
    branches, the verdict, and an optional fix suggestion.
    """
    test_id: str
    target_function: str
    target_file: str
    synthesized_test_code: str
    base_outcome: ExecutionOutcome
    head_outcome: ExecutionOutcome
    verdict: DifferentialVerdict
    category: str = "general"
    suggested_patch: Optional[str] = None
    patch_verified: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_regression(self) -> bool:
        return self.verdict == DifferentialVerdict.REGRESSION_PROVEN

    @property
    def is_verified_fix(self) -> bool:
        return self.verdict == DifferentialVerdict.BUGFIX_VERIFIED


def evaluate_truth_table(base: ExecutionOutcome, head: ExecutionOutcome) -> DifferentialVerdict:
    """Compare base vs head outcomes and return a classification."""
    if base.status == ExecutionStatus.TIMEOUT or head.status == ExecutionStatus.TIMEOUT:
        return DifferentialVerdict.TIMEOUT_EXCEEDED

    base_passed = (base.status == ExecutionStatus.PASS)
    head_passed = (head.status == ExecutionStatus.PASS)

    if base_passed and not head_passed:
        return DifferentialVerdict.REGRESSION_PROVEN
    elif not base_passed and head_passed:
        return DifferentialVerdict.BUGFIX_VERIFIED
    elif base_passed and head_passed:
        return DifferentialVerdict.NEUTRAL_PASS
    else:
        return DifferentialVerdict.INCOMPATIBLE_TEST
