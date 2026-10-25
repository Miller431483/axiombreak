import os
import sys
import time
import tempfile
import subprocess
import re
from typing import Tuple, Optional
from axiombreak.core.truth_table import (
    ExecutionOutcome,
    ExecutionStatus,
    ProofArtifact,
    evaluate_truth_table,
)
from axiombreak.core.ast_analyzer import ChangedFunction


class ExecutionSandbox:
    """Runs generated tests inside a temporary directory and child process."""

    def __init__(self, timeout_seconds: float = 15.0):
        self.timeout_seconds = timeout_seconds

    def execute_in_isolation(
        self,
        module_source: str,
        test_source: str,
        module_name: str = "target_module",
    ) -> ExecutionOutcome:
        start_time = time.perf_counter()

        with tempfile.TemporaryDirectory(prefix="axiombreak_") as tmpdir:
            module_file = os.path.join(tmpdir, f"{module_name}.py")
            with open(module_file, "w", encoding="utf-8") as f:
                f.write(module_source)

            test_file = os.path.join(tmpdir, "test_harness.py")
            if "__main__" not in test_source:
                test_source += (
                    "\n\nif __name__ == '__main__':\n"
                    "    import unittest\n"
                    "    unittest.main()\n"
                )

            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_source)

            env = os.environ.copy()
            env["PYTHONPATH"] = tmpdir
            env["PYTHONDONTWRITEBYTECODE"] = "1"

            try:
                proc = subprocess.run(
                    [sys.executable, "-B", test_file],
                    cwd=tmpdir,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=self.timeout_seconds,
                )
                duration_ms = (time.perf_counter() - start_time) * 1000

                stdout = proc.stdout
                stderr = proc.stderr
                exit_code = proc.returncode

                if exit_code == 0:
                    return ExecutionOutcome(
                        status=ExecutionStatus.PASS,
                        exit_code=0,
                        stdout=stdout,
                        stderr=stderr,
                        execution_time_ms=duration_ms,
                    )

                exc_type, fail_msg = self._extract_failure_details(stderr or stdout)
                is_assertion = (exc_type == "AssertionError") or "FAIL:" in (stderr or stdout)
                status = ExecutionStatus.FAIL if is_assertion else ExecutionStatus.ERROR

                return ExecutionOutcome(
                    status=status,
                    exit_code=exit_code,
                    stdout=stdout,
                    stderr=stderr,
                    execution_time_ms=duration_ms,
                    exception_type=exc_type,
                    failure_message=fail_msg,
                )

            except subprocess.TimeoutExpired:
                duration_ms = (time.perf_counter() - start_time) * 1000
                return ExecutionOutcome(
                    status=ExecutionStatus.TIMEOUT,
                    exit_code=-1,
                    stderr=f"Timed out after {self.timeout_seconds}s",
                    execution_time_ms=duration_ms,
                )
            except Exception as e:
                duration_ms = (time.perf_counter() - start_time) * 1000
                return ExecutionOutcome(
                    status=ExecutionStatus.ERROR,
                    exit_code=-1,
                    stderr=str(e),
                    execution_time_ms=duration_ms,
                    exception_type=type(e).__name__,
                    failure_message=str(e),
                )

    def _extract_failure_details(
        self, output: str
    ) -> Tuple[Optional[str], Optional[str]]:
        lines = output.strip().splitlines()
        exc_type = None
        fail_msg = None

        for line in reversed(lines):
            match = re.match(
                r"^([A-Z][a-zA-Z0-9_]*(?:Error|Exception)):\s*(.*)$", line.strip()
            )
            if match:
                exc_type = match.group(1)
                fail_msg = match.group(2)
                break

        if not exc_type and "AssertionError" in output:
            exc_type = "AssertionError"

        return exc_type, fail_msg

    def run_differential_proof(
        self,
        test_id: str,
        changed_fn: ChangedFunction,
        test_code: str,
        base_source: str,
        head_source: str,
        category: str = "general",
    ) -> ProofArtifact:
        base_outcome = self.execute_in_isolation(base_source, test_code)
        head_outcome = self.execute_in_isolation(head_source, test_code)

        verdict = evaluate_truth_table(base_outcome, head_outcome)

        return ProofArtifact(
            test_id=test_id,
            target_function=changed_fn.name,
            target_file=changed_fn.file_path,
            synthesized_test_code=test_code,
            base_outcome=base_outcome,
            head_outcome=head_outcome,
            verdict=verdict,
            category=category,
            metadata={
                "risk_flags": changed_fn.critical_risk_flags,
                "ast_diff_summary": changed_fn.ast_diff_summary,
            },
        )
