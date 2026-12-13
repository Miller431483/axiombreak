import os
import subprocess
from pathlib import Path
import unittest
from click.testing import CliRunner
from axiombreak.cli import main


class TestCLI(unittest.TestCase):

    def setUp(self):
        self.runner = CliRunner()
        self.repo_root = os.path.dirname(os.path.dirname(__file__))

    def test_info_command(self):
        res = self.runner.invoke(main, ["info"])
        self.assertEqual(res.exit_code, 0)
        self.assertIn("axiombreak", res.output)

    def test_scan_file_and_dir(self):
        base_file = os.path.join(
            self.repo_root,
            "benchmarks",
            "cases",
            "regression_null_coercion",
            "base.py",
        )
        res = self.runner.invoke(main, ["scan", base_file])
        self.assertEqual(res.exit_code, 0)
        self.assertIn("extract_username", res.output)

        cases_dir = os.path.join(self.repo_root, "benchmarks", "cases")
        res_dir = self.runner.invoke(main, ["scan", cases_dir])
        self.assertEqual(res_dir.exit_code, 0)
        self.assertIn("paginate", res_dir.output)

    def test_falsify_detects_regression_and_exit_code(self):
        base_file = os.path.join(
            self.repo_root,
            "benchmarks",
            "cases",
            "regression_null_coercion",
            "base.py",
        )
        head_file = os.path.join(
            self.repo_root,
            "benchmarks",
            "cases",
            "regression_null_coercion",
            "head.py",
        )
        res = self.runner.invoke(
            main,
            [
                "falsify",
                "--base-file",
                base_file,
                "--head-file",
                head_file,
                "--provider",
                "deterministic",
                "--exit-on-regression",
            ],
        )
        self.assertEqual(res.exit_code, 1)
        self.assertIn("REGRESSION", res.output)

    def test_falsify_rejects_an_unavailable_git_ref(self):
        result = self.runner.invoke(
            main, ["falsify", "--base-ref", "axiombreak-missing-ref", "--head-ref", "HEAD"]
        )
        self.assertEqual(result.exit_code, 2)
        self.assertIn("Could not resolve Git commit", result.output)

    def test_falsify_ignores_files_only_present_in_the_head(self):
        def git(*args):
            subprocess.run(["git", *args], check=True, capture_output=True)

        with self.runner.isolated_filesystem():
            git("init")
            git("config", "user.name", "Axiombreak tests")
            git("config", "user.email", "tests@example.com")
            git("commit", "--allow-empty", "-m", "Base")
            Path("new script.py").write_text("def added():\n    return 1\n", encoding="utf-8")
            git("add", "new script.py")
            git("commit", "-m", "Add a new module")
            result = self.runner.invoke(
                main, ["falsify", "--base-ref", "HEAD^", "--head-ref", "HEAD"]
            )

        self.assertEqual(result.exit_code, 0)
        self.assertIn("No changed Python files found", result.output)


if __name__ == "__main__":
    unittest.main()
