from typing import List, Optional
import re
from axiombreak.providers.base import LLMProvider
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.truth_table import CandidateInvariant


class DeterministicProvider(LLMProvider):
    """
    Rule-based test generator. Works offline without an API key by probing
    common boundary conditions (None, empty collections, 0, slice bounds).
    """

    @property
    def name(self) -> str:
        return "deterministic"

    def generate_counterexamples(
        self,
        changed_fn: ChangedFunction,
        invariants: List[CandidateInvariant],
        base_source: str,
        head_source: str,
    ) -> List[str]:
        tests: List[str] = []
        fn_name = changed_fn.name
        sig = changed_fn.head_sig or changed_fn.base_sig

        if not sig:
            return tests

        args = [a for a in sig.args if a.name not in ("self", "cls")]
        num_args = len(args)
        import_stmt = f"from target_module import {fn_name}"

        if num_args == 1:
            tests.append(
                f'''import unittest
{import_stmt}

class TestBoundaryEdgeCases(unittest.TestCase):
    def test_empty_or_zero_boundary(self):
        for val in ["", [], {{}}, 0]:
            try:
                {fn_name}(val)
            except (TypeError, ValueError):
                continue
            except Exception as e:
                self.fail(f"Unexpected {{type(e).__name__}} for input {{val!r}}: {{e}}")

if __name__ == '__main__':
    unittest.main()
'''.strip()
            )

        if num_args >= 1:
            none_call_args = ", ".join(
                ["None"] + [repr(self._sample_value(a.annotation or "")) for a in args[1:]]
            )
            tests.append(
                f'''import unittest
{import_stmt}

class TestNullSafetyInvariant(unittest.TestCase):
    def test_none_parameter_handling(self):
        try:
            {fn_name}({none_call_args})
        except (TypeError, ValueError):
            pass

if __name__ == '__main__':
    unittest.main()
'''.strip()
            )

        has_slice_risk = any(
            "INDEX_SLICE" in f or "BOUNDARY" in f for f in changed_fn.critical_risk_flags
        )
        if has_slice_risk or "slice" in fn_name.lower() or "page" in fn_name.lower():
            if num_args >= 1:
                tests.append(
                    f'''import unittest
{import_stmt}

class TestOffByOnePagination(unittest.TestCase):
    def test_exact_boundary_partition(self):
        sample_data = list(range(10))
        try:
            {fn_name}([])
        except Exception as e:
            self.fail(f"Empty input failed: {{e}}")

        try:
            res_full = {fn_name}(sample_data)
            if isinstance(res_full, (list, tuple, str)):
                self.assertTrue(len(res_full) <= len(sample_data))
        except Exception as e:
            self.fail(f"Boundary check failed: {{e}}")

if __name__ == '__main__':
    unittest.main()
'''.strip()
                )

        sample_args_repr = repr(
            tuple(self._sample_value(a.annotation or "") for a in args)
        )
        tests.append(
            f'''import unittest
{import_stmt}

class TestDeterminismInvariant(unittest.TestCase):
    def test_idempotent_execution(self):
        sample_args = {sample_args_repr}
        try:
            res1 = {fn_name}(*sample_args)
            res2 = {fn_name}(*sample_args)
            self.assertEqual(res1, res2)
        except (TypeError, ValueError):
            pass

if __name__ == '__main__':
    unittest.main()
'''.strip()
        )

        return tests

    def _sample_value(self, ann_str: str) -> object:
        ann = ann_str.lower()
        if "int" in ann:
            return 1
        if "str" in ann:
            return "test"
        if "list" in ann:
            return [1, 2, 3]
        if "dict" in ann:
            return {"key": "value"}
        if "bool" in ann:
            return True
        return 0

    def generate_patch(
        self,
        changed_fn: ChangedFunction,
        failing_test_code: str,
        error_trace: str,
        base_source: str,
        head_source: str,
    ) -> Optional[str]:
        if "NoneType" in error_trace and "'NoneType' object has no attribute" in error_trace:
            match = re.search(
                r"AttributeError: 'NoneType' object has no attribute '(\w+)'", error_trace
            )
            attr = match.group(1) if match else "attr"
            return (
                f"# Add a None check before calling '.{attr}':\n"
                f"# if param is None:\n"
                f"#     return None  # or default value\n"
            )

        if "IndexError" in error_trace or "off by one" in error_trace.lower():
            return (
                "# Check slice/index bounds — make sure empty inputs and end-of-range\n"
                "# indices are handled before indexing.\n"
            )

        return "# Review changed conditions in this function against the base version.\n"
