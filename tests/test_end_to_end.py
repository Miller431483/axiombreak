import unittest
from axiombreak.core.ast_analyzer import analyze_ast_differential
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.core.red_team import RedTeamEngine
from axiombreak.core.blue_team import BlueTeamEngine
from axiombreak.providers.deterministic import DeterministicProvider
from axiombreak.reporters.terminal import TerminalReporter
from axiombreak.reporters.github_pr import GitHubPRReporter
from axiombreak.reporters.json_report import JSONReporter


class TestEndToEndPipeline(unittest.TestCase):

    def test_full_regression_lifecycle(self):
        base_code = """
def format_user(user):
    if user is None:
        return 'Guest'
    return user.get('name', 'Unknown')
"""
        head_code = """
def format_user(user):
    return user.get('name', 'Unknown')
"""
        changed_fns = analyze_ast_differential(base_code, head_code, file_path="users.py")
        self.assertEqual(len(changed_fns), 1)

        sandbox = ExecutionSandbox(timeout_seconds=15.0)
        provider = DeterministicProvider()
        red_team = RedTeamEngine(provider=provider, sandbox=sandbox)
        blue_team = BlueTeamEngine(provider=provider, sandbox=sandbox)

        campaign = red_team.run_campaign(
            changed_fns[0], base_source=base_code, head_source=head_code
        )
        self.assertTrue(campaign.has_regressions)
        self.assertEqual(len(campaign.proven_regressions), 1)

        reg = campaign.proven_regressions[0]
        repaired = blue_team.attempt_repair(
            reg, changed_fn=changed_fns[0], base_source=base_code, head_source=head_code
        )
        self.assertIsNotNone(repaired.suggested_patch)

        term_out = TerminalReporter().render_campaign_results([campaign])
        self.assertIn("REGRESSION:", term_out)

        gh_out = GitHubPRReporter().render_markdown_comment([campaign])
        self.assertIn("1 regression(s) detected", gh_out)
        self.assertIn("Reproducing test", gh_out)

        json_out = JSONReporter().render_json([campaign])
        self.assertIn("REGRESSION_PROVEN", json_out)


if __name__ == "__main__":
    unittest.main()
