# axiombreak

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-brightgreen.svg)](https://www.python.org/)
[![CI](https://img.shields.io/badge/CI-passing-success.svg)](.github/workflows/ci.yml)

Differential regression testing for pull requests.

Instead of leaving static review comments, `axiombreak` parses the AST diff between `base` and `head`, generates targeted unit tests around changed functions, and executes those tests against both versions in a separate subprocess. A regression is only reported when a test passes on `base` and fails on `head`.

---

## Why

Existing CI only runs the test suite that was written before a PR was opened. And most PR authors write tests for the happy path they intended to change, not the edge cases they accidentally broke.

`axiombreak` treats every modified function as a target:

1. Parse `base` and `head` ASTs to find functions whose signature, return type, exception profile, or body changed.
2. Extract candidate boundary properties (null handling, empty inputs, zero/negative numbers, slice bounds, idempotency).
3. Generate self-contained `unittest` harnesses (offline via AST heuristics, or via OpenAI models when `OPENAI_API_KEY` is set).
4. Run each test in a temporary directory against `base` and against `head`:

```text
Base     Head     Verdict
----     ----     -------
PASS     FAIL     REGRESSION_PROVEN   (PR broke existing behavior)
FAIL     PASS     BUGFIX_VERIFIED     (PR fixed a previously failing case)
PASS     PASS     NEUTRAL_PASS        (ignored)
FAIL     FAIL     INCOMPATIBLE_TEST   (ignored)
```

Every reported regression includes a generated test that passed on the base and failed on the head. Review the test and its output to confirm that the behavior change is unintended.

---

## Install

```bash
git clone https://github.com/Miller431483/axiombreak.git
cd axiombreak
pip install -e .
```

---

## Usage

### Compare two files directly

```bash
axiombreak falsify \
  --base-file benchmarks/cases/regression_null_coercion/base.py \
  --head-file benchmarks/cases/regression_null_coercion/head.py
```

```text
========================================================================
  AXIOMBREAK REPORT
========================================================================
Functions checked  : 1
Tests executed     : 3
Regressions found  : 1
Fixes verified     : 0
Unchanged / passing: 0
------------------------------------------------------------------------

[extract_username] (benchmarks/cases/regression_null_coercion/head.py)
  [!] REGRESSION: test_extract_username_adv_02
      base : PASS
      head : ERROR
      error: AttributeError: 'NoneType' object has no attribute 'get'
      suggested fix:
        # Add a None check before calling '.get':
        # if param is None:
        #     return None  # or default value

========================================================================
```

### Compare two Git refs

```bash
# Check all changed Python files between origin/main and HEAD
axiombreak falsify --base-ref origin/main --head-ref HEAD --exit-on-regression

# Or target a single file and write a GitHub PR markdown report
axiombreak falsify \
  --base-ref origin/main \
  --head-ref HEAD \
  --file src/parser.py \
  --format github \
  --output pr_comment.md
```

### Scan a file or directory for untyped boundaries

```bash
axiombreak scan axiombreak/
```

### Run the built-in benchmark cases

```bash
axiombreak benchmark
```

```text
--------------------------------------------------------------------
  axiombreak benchmark suite
--------------------------------------------------------------------
  bugfix_empty_string            FIX VERIFIED (base=FAIL, head=PASS)
  regression_null_coercion       REGRESSION (base=PASS, head=FAIL)
  regression_off_by_one          REGRESSION (base=PASS, head=FAIL)
--------------------------------------------------------------------
Cases run         : 3
Regressions caught: 2
Fixes verified    : 1
--------------------------------------------------------------------
```

---

## GitHub Action

Save this as `.github/workflows/axiombreak.yml` in the Python repository you want to check:

```yaml
name: axiombreak
on:
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: Miller431483/axiombreak@v0.1.1
        with:
          fail-on-regression: true
```

The action compares the pull request's base and head commits and adds the report
to the job summary. It uses the deterministic test generator by default, so the
workflow needs no API key. For events other than `pull_request`, pass both
`base-ref` and `head-ref` explicitly.

The runner executes the compared Python code and generated tests. A temporary
directory and subprocess do not provide a security boundary. Use an ephemeral
runner with read-only permissions and no secrets for untrusted pull requests.

---

## Running tests

```bash
python -m unittest discover tests
```

## License

Apache-2.0. See [LICENSE](LICENSE).
