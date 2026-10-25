from typing import List
from axiombreak.core.red_team import RedTeamCampaignResult


class TerminalReporter:
    """Formats campaign results as plain-text terminal output."""

    def render_campaign_results(self, results: List[RedTeamCampaignResult]) -> str:
        lines: List[str] = []
        lines.append("=" * 72)
        lines.append("  AXIOMBREAK REPORT")
        lines.append("=" * 72)

        total_regressions = sum(len(r.proven_regressions) for r in results)
        total_fixes = sum(len(r.verified_fixes) for r in results)
        total_neutral = sum(len(r.neutral_tests) for r in results)
        total_proofs = sum(r.total_proofs_generated for r in results)

        lines.append(f"Functions checked  : {len(results)}")
        lines.append(f"Tests executed     : {total_proofs}")
        lines.append(f"Regressions found  : {total_regressions}")
        lines.append(f"Fixes verified     : {total_fixes}")
        lines.append(f"Unchanged / passing: {total_neutral}")
        lines.append("-" * 72)

        for res in results:
            lines.append(f"\n[{res.target_function}] ({res.target_file})")

            if not res.has_regressions and not res.has_verified_fixes:
                lines.append("  ok - no regressions found")
                continue

            for reg in res.proven_regressions:
                lines.append(f"  [!] REGRESSION: {reg.test_id}")
                lines.append(f"      base : {reg.base_outcome.status.value}")
                lines.append(f"      head : {reg.head_outcome.status.value}")
                if reg.head_outcome.exception_type:
                    lines.append(
                        f"      error: {reg.head_outcome.exception_type}: {reg.head_outcome.failure_message}"
                    )
                if reg.suggested_patch:
                    lines.append("      suggested fix:")
                    for pline in reg.suggested_patch.splitlines():
                        lines.append(f"        {pline}")

            for fix in res.verified_fixes:
                lines.append(f"  [+] FIX VERIFIED: {fix.test_id}")
                lines.append(f"      base : {fix.base_outcome.status.value}")
                lines.append(f"      head : {fix.head_outcome.status.value}")

        lines.append("\n" + "=" * 72)
        return "\n".join(lines)
