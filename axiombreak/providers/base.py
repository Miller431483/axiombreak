from abc import ABC, abstractmethod
from typing import List, Optional
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.truth_table import CandidateInvariant


class LLMProvider(ABC):
    """Interface for test-generation and patch-suggestion backends."""

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def generate_counterexamples(
        self,
        changed_fn: ChangedFunction,
        invariants: List[CandidateInvariant],
        base_source: str,
        head_source: str,
    ) -> List[str]:
        """Return a list of self-contained unittest scripts targeting `changed_fn`."""
        pass

    @abstractmethod
    def generate_patch(
        self,
        changed_fn: ChangedFunction,
        failing_test_code: str,
        error_trace: str,
        base_source: str,
        head_source: str,
    ) -> Optional[str]:
        """Return a patch snippet or comment for a failing regression test."""
        pass
