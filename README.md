# axiombreak

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-brightgreen.svg)](https://www.python.org/)
[![CI](https://img.shields.io/badge/CI-passing-success.svg)](.github/workflows/ci.yml)

Differential regression testing for pull requests.

Instead of leaving static review comments, `axiombreak` parses the AST diff between `base` and `head`, generates targeted unit tests around changed functions, and executes those tests against both versions in an isolated subprocess. A regression is only reported when a test passes on `base` and fails on `head`.

---

## Why

Existing CI only runs the test suite that was written before a PR was opened. And most PR authors write tests for the happy path they intended to change, not the edge cases they accidentally broke.

`axiombreak` treats every modified function as a target:

1. Parse `base` and `head` ASTs to find functions whose signature, return type, exception profile, or body changed.
2. Extract candidate boundary properties (null handling, empty inputs, zero/negative numbers, slice bounds, idempotency).
3. Generate self-contained `unittest` harnesses (offline via AST heuristics, or via OpenAI models when `OPENAI_API_KEY` is set).
4. Run each test in an isolated temporary directory against `base` and against `head`:

```text
Base     Head     Verdict
----     ----     -------
PASS     FAIL     REGRESSION_PROVEN   (PR broke existing behavior)
FAIL     PASS     BUGFIX_VERIFIED     (PR fixed a previously failing case)
PASS     PASS     NEUTRAL_PASS        (ignored)
FAIL     FAIL     INCOMPATIBLE_TEST   (ignored)
```

Because every reported regression comes from an actual test process that exited `0` on `base` and non-zero on `head`, false positives from speculative static analysis are eliminated.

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

You can run `axiombreak` on pull requests in GitHub Actions:

```yaml
name: axiombreak

on:
  pull_request:
    branches: [ main ]

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Run differential regression check
        uses: ./
        with:
          base-ref: origin/${{ github.base_ref }}
          head-ref: HEAD
          fail-on-regression: true
          openai-api-key: ${{ secrets.OPENAI_API_KEY }} # optional
```

If `openai-api-key` is omitted, `axiombreak` runs using the offline deterministic test generator.

---

## Running tests

```bash
python -m unittest discover tests
```

## License

Apache-2.0. See [LICENSE](LICENSE).
