# Contributing

Bug reports, test cases, and pull requests are welcome.

## Local setup

```bash
git clone https://github.com/your-username/axiombreak.git
cd axiombreak
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\activate
pip install -e .
```

Run tests and benchmarks before opening a PR:

```bash
python -m unittest discover tests
python -m benchmarks.run_benchmarks
```

## Adding a benchmark case

1. Create a folder under `benchmarks/cases/<case_name>/`.
2. Add `base.py` (original code) and `head.py` (modified code with a regression or fix).
3. Run `python -m benchmarks.run_benchmarks` to verify the outcome.
