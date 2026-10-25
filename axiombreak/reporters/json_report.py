import json
from typing import List, Dict, Any
from axiombreak.core.red_team import RedTeamCampaignResult
from axiombreak import __version__


class JSONReporter:
    """Serializes campaign results to JSON."""

    def to_dict(self, results: List[RedTeamCampaignResult]) -> Dict[str, Any]:
        return {
            "version": __version__,
            "summary": {
                "functions_analyzed": len(results),
                "total_regressions": sum(len(r.proven_regressions) for r in results),
                "total_fixes": sum(len(r.verified_fixes) for r in results),
                "total_proofs": sum(r.total_proofs_generated for r in results),
            },
            "results": [
                {
                    "target_function": r.target_function,
                    "target_file": r.target_file,
                    "regressions": [
                        {
                            "test_id": p.test_id,
                            "verdict": p.verdict.value,
                            "base_outcome": {
                                "status": p.base_outcome.status.value,
                                "exit_code": p.base_outcome.exit_code,
                                "duration_ms": round(p.base_outcome.execution_time_ms, 2),
                            },
                            "head_outcome": {
                                "status": p.head_outcome.status.value,
                                "exit_code": p.head_outcome.exit_code,
                                "exception_type": p.head_outcome.exception_type,
                                "failure_message": p.head_outcome.failure_message,
                                "duration_ms": round(p.head_outcome.execution_time_ms, 2),
                            },
                            "test_code": p.synthesized_test_code,
                            "suggested_patch": p.suggested_patch,
                            "patch_verified": p.patch_verified,
                        }
                        for p in r.proven_regressions
                    ],
                    "verified_fixes": [
                        {
                            "test_id": p.test_id,
                            "verdict": p.verdict.value,
                            "base_outcome": {
                                "status": p.base_outcome.status.value,
                                "exit_code": p.base_outcome.exit_code,
                            },
                            "head_outcome": {
                                "status": p.head_outcome.status.value,
                                "exit_code": p.head_outcome.exit_code,
                            },
                        }
                        for p in r.verified_fixes
                    ],
                }
                for r in results
            ],
        }

    def render_json(self, results: List[RedTeamCampaignResult], indent: int = 2) -> str:
        return json.dumps(self.to_dict(results), indent=indent)
