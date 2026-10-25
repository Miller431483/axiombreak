from typing import List
from axiombreak.core.red_team import RedTeamCampaignResult


class GitHubPRReporter:
    """Formats results as a Markdown comment for GitHub PRs."""

    def render_markdown_comment(self, results: List[RedTeamCampaignResult]) -> str:
        total_regressions = sum(len(r.proven_regressions) for r in results)
        total_fixes = sum(len(r.verified_fixes) for r in results)

        md: List[str] = []
        md.append("## AxiomBreak Differential Test Report")
        md.append("")

        if total_regressions > 0:
            md.append(f"> **{total_regressions} regression(s) detected.**")
            md.append(
                "> Generated unit tests passed on `base` and failed on `head`."
            )
        elif total_fixes > 0:
            md.append(f"> **{total_fixes} bugfix(es) confirmed.**")
            md.append(
                "> Generated tests failed on `base` and passed on `head`."
            )
        else:
            md.append("> No regressions detected across all tested functions.")

        md.append("")
        md.append("| Function | File | Regressions | Fixes | Status |")
        md.append("|:---|:---|:---:|:---:|:---|")

        for res in results:
            n_reg = len(res.proven_regressions)
            n_fix = len(res.verified_fixes)
            status = (
                "REGRESSION"
                if n_reg > 0
                else ("FIX VERIFIED" if n_fix > 0 else "OK")
            )
            md.append(
                f"| `{res.target_function}` | `{res.target_file}` | {n_reg} | {n_fix} | {status} |"
            )

        md.append("")

        for res in results:
            for reg in res.proven_regressions:
                md.append(
                    f"### Regression in `{reg.target_function}` (`{reg.test_id}`)"
                )
                md.append("")
                md.append("- **Result:** `BASE = PASS` -> `HEAD = FAIL`")
                if reg.head_outcome.exception_type:
                    md.append(
                        f"- **Error:** `{reg.head_outcome.exception_type}`: {reg.head_outcome.failure_message}"
                    )
                md.append("")
                md.append("<details><summary>Reproducing test</summary>")
                md.append("")
                md.append("```python")
                md.append(reg.synthesized_test_code)
                md.append("```")
                md.append("</details>")
                md.append("")

                if reg.suggested_patch:
                    md.append("<details><summary>Suggested fix</summary>")
                    md.append("")
                    md.append("```python")
                    md.append(reg.suggested_patch)
                    md.append("```")
                    md.append("</details>")
                    md.append("")

            for fix in res.verified_fixes:
                md.append(
                    f"### Verified fix in `{fix.target_function}` (`{fix.test_id}`)"
                )
                md.append(
                    f"- Confirmed `{fix.target_function}` fixes a previously failing case."
                )
                md.append("")

        return "\n".join(md)
