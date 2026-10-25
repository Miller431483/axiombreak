from axiombreak.core.truth_table import ProofArtifact, ExecutionStatus
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.providers.base import LLMProvider


class BlueTeamEngine:
    """Generates candidate patches for confirmed regressions and tests them in the sandbox."""

    def __init__(self, provider: LLMProvider, sandbox: ExecutionSandbox):
        self.provider = provider
        self.sandbox = sandbox

    def attempt_repair(
        self,
        artifact: ProofArtifact,
        changed_fn: ChangedFunction,
        base_source: str,
        head_source: str,
    ) -> ProofArtifact:
        if not artifact.is_regression:
            return artifact

        error_trace = artifact.head_outcome.stderr or artifact.head_outcome.stdout

        patch = self.provider.generate_patch(
            changed_fn=changed_fn,
            failing_test_code=artifact.synthesized_test_code,
            error_trace=error_trace,
            base_source=base_source,
            head_source=head_source,
        )

        artifact.suggested_patch = patch

        if patch and not patch.startswith("#"):
            try:
                repair_outcome = self.sandbox.execute_in_isolation(
                    module_source=patch,
                    test_source=artifact.synthesized_test_code,
                )
                if repair_outcome.status == ExecutionStatus.PASS:
                    artifact.patch_verified = True
            except Exception:
                artifact.patch_verified = False

        return artifact
