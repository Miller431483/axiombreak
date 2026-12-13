import sys
import os
import subprocess
from typing import Optional, List
import click

from axiombreak import __version__
from axiombreak.core.ast_analyzer import analyze_ast_differential, parse_module_functions
from axiombreak.core.sandbox import ExecutionSandbox
from axiombreak.core.red_team import RedTeamEngine, RedTeamCampaignResult
from axiombreak.core.blue_team import BlueTeamEngine
from axiombreak.providers.factory import get_provider
from axiombreak.reporters.terminal import TerminalReporter
from axiombreak.reporters.github_pr import GitHubPRReporter
from axiombreak.reporters.json_report import JSONReporter


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _get_git_file_content(ref: str, file_path: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            ["git", "show", f"{ref}:{file_path}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=True,
        )
        return proc.stdout
    except Exception:
        return None


def _resolve_git_commit(ref: str) -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if proc.returncode:
        raise click.UsageError(f"Could not resolve Git commit {ref!r}. Fetch both refs before comparing.")
    return proc.stdout.strip()


def _get_changed_python_files(base_commit: str, head_commit: str) -> List[str]:
    proc = subprocess.run(
        [
            "git", "diff", "--name-only", "--no-renames", "--diff-filter=M", "-z",
            base_commit, head_commit, "--",
        ],
        capture_output=True,
    )
    if proc.returncode:
        message = os.fsdecode(proc.stderr).strip()
        raise click.UsageError(f"Could not compare Git commits: {message}")
    return [os.fsdecode(path) for path in proc.stdout.split(b"\0") if path.endswith(b".py")]


@click.group()
@click.version_option(version=__version__, prog_name="axiombreak")
def main():
    """Differential regression testing for pull requests."""
    pass


@main.command()
@click.option("--base-file", type=click.Path(exists=True), help="Path to base file.")
@click.option("--head-file", type=click.Path(exists=True), help="Path to head file.")
@click.option("--base-ref", default=None, help="Git ref for base (e.g. origin/main).")
@click.option("--head-ref", default=None, help="Git ref for head (e.g. HEAD).")
@click.option("--file", "target_file", default=None, help="File path when comparing git refs.")
@click.option(
    "--provider",
    type=click.Choice(["auto", "openai", "deterministic"]),
    default="auto",
)
@click.option("--model", default="gpt-4o-mini", help="Model name for OpenAI provider.")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["terminal", "github", "json"]),
    default="terminal",
)
@click.option("--output", "output_path", type=click.Path(), default=None, help="Write report to file.")
@click.option(
    "--exit-on-regression/--no-exit-on-regression",
    default=False,
    help="Exit with code 1 if any regressions are found.",
)
def falsify(
    base_file: Optional[str],
    head_file: Optional[str],
    base_ref: Optional[str],
    head_ref: Optional[str],
    target_file: Optional[str],
    provider: str,
    model: str,
    output_format: str,
    output_path: Optional[str],
    exit_on_regression: bool,
):
    """Compare base vs head versions and run generated tests against both."""
    file_pairs: List[tuple] = []

    if base_file and head_file:
        with open(base_file, "r", encoding="utf-8") as f:
            b_code = f.read()
        with open(head_file, "r", encoding="utf-8") as f:
            h_code = f.read()
        file_pairs.append((head_file, b_code, h_code))
    elif base_ref and head_ref:
        base_commit = _resolve_git_commit(base_ref)
        head_commit = _resolve_git_commit(head_ref)
        files = [target_file] if target_file else _get_changed_python_files(base_commit, head_commit)
        if not files:
            click.echo("No changed Python files found between the given refs.")
            sys.exit(0)
        for fp in files:
            b_code = _get_git_file_content(base_commit, fp)
            h_code = _get_git_file_content(head_commit, fp)
            if b_code is not None and h_code is not None:
                file_pairs.append((fp, b_code, h_code))
        if not file_pairs:
            click.echo(f"Error: could not read file(s) from refs {base_ref}..{head_ref}", err=True)
            sys.exit(2)
    else:
        click.echo(
            "Error: pass either (--base-file and --head-file) or (--base-ref and --head-ref).",
            err=True,
        )
        sys.exit(2)

    provider_inst = get_provider(
        provider_name=provider if provider != "auto" else None, model=model
    )
    sandbox = ExecutionSandbox()
    red_team = RedTeamEngine(provider=provider_inst, sandbox=sandbox)
    blue_team = BlueTeamEngine(provider=provider_inst, sandbox=sandbox)

    campaign_results: List[RedTeamCampaignResult] = []

    for display_file, base_code, head_code in file_pairs:
        changed_fns = analyze_ast_differential(base_code, head_code, file_path=display_file)
        for fn in changed_fns:
            if fn.change_type == "DELETED":
                continue
            res = red_team.run_campaign(fn, base_source=base_code, head_source=head_code)
            for reg in res.proven_regressions:
                blue_team.attempt_repair(
                    reg, changed_fn=fn, base_source=base_code, head_source=head_code
                )
            campaign_results.append(res)

    if not campaign_results:
        click.echo("No modified functions detected.")
        sys.exit(0)

    if output_format == "terminal":
        rendered = TerminalReporter().render_campaign_results(campaign_results)
    elif output_format == "github":
        rendered = GitHubPRReporter().render_markdown_comment(campaign_results)
    else:
        rendered = JSONReporter().render_json(campaign_results)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(rendered)
        click.echo(f"Wrote report to {output_path}")
    else:
        click.echo(rendered)

    total_regressions = sum(len(r.proven_regressions) for r in campaign_results)
    if exit_on_regression and total_regressions > 0:
        sys.exit(1)


@main.command()
@click.argument("target_path", type=click.Path(exists=True))
def scan(target_path: str):
    """Inspect a Python file or directory for untyped parameters and raised exceptions."""
    paths: List[str] = []
    if os.path.isfile(target_path):
        paths.append(target_path)
    else:
        for root, _, files in os.walk(target_path):
            for name in sorted(files):
                if name.endswith(".py"):
                    paths.append(os.path.join(root, name))

    for path in paths:
        with open(path, "r", encoding="utf-8") as f:
            code = f.read()
        funcs = parse_module_functions(code)
        if not funcs:
            continue
        click.echo(f"\n{path} ({len(funcs)} function(s)):")
        click.echo("-" * 60)
        for name, sig in funcs.items():
            args_str = ", ".join(
                [f"{a.name}: {a.annotation or 'Any'}" for a in sig.args]
            )
            click.echo(f"  {name}({args_str}) -> {sig.return_annotation or 'Any'}")
            if not sig.has_type_hints:
                click.echo("    note: no type annotations")
            if sig.raises:
                click.echo(f"    raises: {', '.join(sig.raises)}")


@main.command()
def benchmark():
    """Run the built-in regression test cases."""
    from benchmarks.run_benchmarks import run_all_benchmarks

    run_all_benchmarks()


@main.command()
def info():
    """Print version and active provider configuration."""
    click.echo(f"axiombreak {__version__}")
    has_openai = bool(os.environ.get("OPENAI_API_KEY"))
    click.echo(
        f"provider: {'openai' if has_openai else 'deterministic (OPENAI_API_KEY not set)'}"
    )
    click.echo("sandbox timeout: 8.0s")


if __name__ == "__main__":
    main()
