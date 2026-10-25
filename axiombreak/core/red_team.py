from dataclasses import dataclass, field
from typing import List
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.invariant_miner import InvariantMiner
from axiombreak.core.truth_table import ProofArtifact, DifferentialVerdict
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.providers.base import LLMProvider


@dataclass
class RedTeamCampaignResult:
    target_function: str
    target_file: str
    proven_regressions: List[ProofArtifact] = field(default_factory=list)
    verified_fixes: List[ProofArtifact] = field(default_factory=list)
    neutral_tests: List[ProofArtifact] = field(default_factory=list)
    incompatible_tests: List[ProofArtifact] = field(default_factory=list)

    @property
    def has_regressions(self) -> bool:
        return len(self.proven_regressions) > 0

    @property
    def has_verified_fixes(self) -> bool:
        return len(self.verified_fixes) > 0

    @property
    def total_proofs_generated(self) -> int:
        return (
            len(self.proven_regressions)
            + len(self.verified_fixes)
            + len(self.neutral_tests)
            + len(self.incompatible_tests)
        )


class RedTeamEngine:
    """Runsinvariant mining, test generation, and differential execution."""

    def __init__(self, provider: LLMProvider, sandbox: ExecutionSandbox):
        self.provider = provider
        self.sandbox = sandbox
        self.miner = InvariantMiner()

    def run_campaign(
        self,
        changed_fn: ChangedFunction,
        base_source: str,
        head_source: str,
    ) -> RedTeamCampaignResult:
        result = RedTeamCampaignResult(
            target_function=changed_fn.name,
            target_file=changed_fn.file_path,
        )

        invariants = self.miner.mine_invariants(changed_fn)
        candidate_tests = self.provider.generate_counterexamples(
            changed_fn=changed_fn,
            invariants=invariants,
            base_source=base_source,
            head_source=head_source,
        )

        for idx, test_code in enumerate(candidate_tests, start=1):
            test_id = f"test_{changed_fn.name}_adv_{idx:02d}"
            artifact = self.sandbox.run_differential_proof(
                test_id=test_id,
                changed_fn=changed_fn,
                test_code=test_code,
                base_source=base_source,
                head_source=head_source,
            )

            if artifact.verdict == DifferentialVerdict.REGRESSION_PROVEN:
                result.proven_regressions.append(artifact)
            elif artifact.verdict == DifferentialVerdict.BUGFIX_VERIFIED:
                result.verified_fixes.append(artifact)
            elif artifact.verdict == DifferentialVerdict.NEUTRAL_PASS:
                result.neutral_tests.append(artifact)
            else:
                result.incompatible_tests.append(artifact)

        return result
