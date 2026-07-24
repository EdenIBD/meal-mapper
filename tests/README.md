# Tests

Use the standard-library `unittest` runner unless a requirement genuinely needs another dependency:

```bash
python -m unittest discover -s tests -v
```

The test plan lives in `docs/05_TEST_PLAN.md`.

The full offline/local release check is:

```bash
python scripts/preflight.py --include-notebook
```
