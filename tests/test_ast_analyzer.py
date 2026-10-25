import unittest
from axiombreak.core.ast_analyzer import (
    parse_module_functions,
    analyze_ast_differential,
    FunctionSignature
)


class TestASTAnalyzer(unittest.TestCase):

    def test_parse_functions(self):
        code = '''
def add(a: int, b: int = 0) -> int:
    """Adds two numbers."""
    if a < 0:
        raise ValueError("Negative number")
    return a + b
'''
        funcs = parse_module_functions(code)
        self.assertIn("add", funcs)
        sig = funcs["add"]
        self.assertEqual(sig.name, "add")
        self.assertEqual(len(sig.args), 2)
        self.assertEqual(sig.args[0].name, "a")
        self.assertEqual(sig.args[0].annotation, "int")
        self.assertTrue(sig.args[1].has_default)
        self.assertEqual(sig.return_annotation, "int")
        self.assertIn("ValueError", sig.raises)

    def test_ast_differential_detection(self):
        base_code = '''
def calculate(x: int) -> int:
    return x * 2
'''
        head_code = '''
def calculate(x: int) -> int:
    if x <= 0:
        raise ValueError("Must be positive")
    return x * 2
'''
        changes = analyze_ast_differential(base_code, head_code, file_path="test.py")
        self.assertEqual(len(changes), 1)
        ch = changes[0]
        self.assertEqual(ch.name, "calculate")
        self.assertEqual(ch.change_type, "MODIFIED")
        self.assertIn("EXCEPTION_INTRODUCTION", ch.critical_risk_flags)


if __name__ == "__main__":
    unittest.main()
