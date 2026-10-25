import os
from axiombreak.core.ast_analyzer import analyze_ast_differential
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.core.red_team import RedTeamEngine
from axiombreak.providers.deterministic import DeterministicProvider


def run_all_benchmarks():
    base_dir = os.path.dirname(__file__)
    cases_dir = os.path.join(base_dir, "cases")

    if not os.path.isdir(cases_dir):
        print(f"Benchmark directory not found: {cases_dir}")
        return

    sandbox = ExecutionSandbox(timeout_seconds=15.0)
    provider = DeterministicProvider()
    red_team = RedTeamEngine(provider=provider, sandbox=sandbox)

    case_dirs = [
        d for d in os.listdir(cases_dir) if os.path.isdir(os.path.join(cases_dir, d))
    ]

    total_cases = len(case_dirs)
    detected_regressions = 0
    verified_fixes = 0

    print("-" * 68)
    print("  axiombreak benchmark suite")
    print("-" * 68)

    for case_name in sorted(case_dirs):
        case_path = os.path.join(cases_dir, case_name)
        base_file = os.path.join(case_path, "base.py")
        head_file = os.path.join(case_path, "head.py")

        if not (os.path.exists(base_file) and os.path.exists(head_file)):
            continue

        with open(base_file, "r", encoding="utf-8") as f:
            base_src = f.read()
        with open(head_file, "r", encoding="utf-8") as f:
            head_src = f.read()

        changed_fns = analyze_ast_differential(base_src, head_src, file_path=case_name)

        case_status = "no change"
        for fn in changed_fns:
            campaign = red_team.run_campaign(
                fn, base_source=base_src, head_source=head_src
            )
            if campaign.has_regressions:
                case_status = "REGRESSION (base=PASS, head=FAIL)"
                detected_regressions += 1
                break
            elif campaign.has_verified_fixes:
                case_status = "FIX VERIFIED (base=FAIL, head=PASS)"
                verified_fixes += 1
                break

        print(f"  {case_name:<30} {case_status}")

    print("-" * 68)
    print(f"Cases run         : {total_cases}")
    print(f"Regressions caught: {detected_regressions}")
    print(f"Fixes verified    : {verified_fixes}")
    print("-" * 68)


if __name__ == "__main__":
    run_all_benchmarks()
