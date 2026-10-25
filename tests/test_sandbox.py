import unittest
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.core.truth_table import (
    ExecutionStatus,
    DifferentialVerdict,
    evaluate_truth_table,
    ExecutionOutcome
)


class TestSandboxAndTruthTable(unittest.TestCase):

    def setUp(self):
        self.sandbox = ExecutionSandbox(timeout_seconds=15.0)

    def test_truth_table_logic(self):
        pass_outcome = ExecutionOutcome(status=ExecutionStatus.PASS, exit_code=0)
        fail_outcome = ExecutionOutcome(status=ExecutionStatus.FAIL, exit_code=1)

        # Base PASS, Head FAIL -> REGRESSION_PROVEN
        self.assertEqual(
            evaluate_truth_table(pass_outcome, fail_outcome),
            DifferentialVerdict.REGRESSION_PROVEN
        )

        # Base FAIL, Head PASS -> BUGFIX_VERIFIED
        self.assertEqual(
            evaluate_truth_table(fail_outcome, pass_outcome),
            DifferentialVerdict.BUGFIX_VERIFIED
        )

        # Base PASS, Head PASS -> NEUTRAL_PASS
        self.assertEqual(
            evaluate_truth_table(pass_outcome, pass_outcome),
            DifferentialVerdict.NEUTRAL_PASS
        )

        # Base FAIL, Head FAIL -> INCOMPATIBLE_TEST
        self.assertEqual(
            evaluate_truth_table(fail_outcome, fail_outcome),
            DifferentialVerdict.INCOMPATIBLE_TEST
        )

    def test_sandbox_passing_execution(self):
        module_code = "def greet(name): return f'hello {name}'"
        test_code = """
import unittest
from target_module import greet

class TestHello(unittest.TestCase):
    def test_greet(self):
        self.assertEqual(greet('world'), 'hello world')

if __name__ == '__main__':
    unittest.main()
"""
        outcome = self.sandbox.execute_in_isolation(module_code, test_code)
        self.assertEqual(outcome.status, ExecutionStatus.PASS)
        self.assertEqual(outcome.exit_code, 0)

    def test_sandbox_failing_execution(self):
        module_code = "def divide(a, b): return a / b"
        test_code = """
import unittest
from target_module import divide

class TestDivide(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(divide(10, 0), 0)

if __name__ == '__main__':
    unittest.main()
"""
        outcome = self.sandbox.execute_in_isolation(module_code, test_code)
        self.assertEqual(outcome.status, ExecutionStatus.ERROR)
        self.assertEqual(outcome.exception_type, "ZeroDivisionError")


if __name__ == "__main__":
    unittest.main()
