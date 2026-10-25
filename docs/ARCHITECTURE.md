# Architecture

`axiombreak` runs a four-stage pipeline on modified Python modules:

```text
git diff / file pair
        |
        v
[1. ast_analyzer]    Parse base & head ASTs, isolate changed functions,
        |            flag signature, return-type, exception, or subscript changes.
        v
[2. invariant_miner] Build a list of candidate properties to probe per function
        |            (None handling, empty/zero inputs, slice bounds, determinism).
        v
[3. provider]        Synthesize standalone unittest scripts targeting those properties.
        |            - DeterministicProvider: offline AST-driven templates
        |            - OpenAIProvider: LLM-generated edge-case tests
        v
[4. sandbox]         Execute each test in an isolated temp dir against base and head,
                     then classify the outcome via the truth table.
```

## Module layout

- `axiombreak/core/ast_analyzer.py` — `FunctionExtractor` walks `ast.Module` trees and records `FunctionSignature` objects (arguments, defaults, annotations, raised exceptions, subscript usage, and AST dump). `analyze_ast_differential` compares two versions of a file and returns `ChangedFunction` entries.
- `axiombreak/core/invariant_miner.py` — Given a `ChangedFunction`, produces `CandidateInvariant` items describing what edge cases should be tested.
- `axiombreak/core/sandbox.py` — `ExecutionSandbox` writes `target_module.py` and `test_harness.py` into a `tempfile.TemporaryDirectory`, runs `python test_harness.py` in a child process with a timeout, and parses tracebacks into `ExecutionOutcome`.
- `axiombreak/core/truth_table.py` — Maps `(base_outcome, head_outcome)` to `REGRESSION_PROVEN`, `BUGFIX_VERIFIED`, `NEUTRAL_PASS`, `INCOMPATIBLE_TEST`, or `TIMEOUT_EXCEEDED`.
- `axiombreak/core/red_team.py` & `blue_team.py` — Orchestrate test execution and optional patch verification.
- `axiombreak/providers/` — Pluggable test-generation backends (`deterministic.py` and `openai_provider.py`).
- `axiombreak/reporters/` — Output formatters for terminal, GitHub PR markdown, and JSON.
