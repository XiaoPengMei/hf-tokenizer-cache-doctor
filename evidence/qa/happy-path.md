# Happy path QA

Verified locally:

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/hf-tokenizer-cache-doctor doctor tests/fixtures/local/healthy-fast --json
.venv/bin/hf-tokenizer-cache-doctor doctor acme/healthy-tokenizer --cache-dir tests/fixtures/cache/healthy --json
```

Expected outcome:

- tests pass
- editable install succeeds
- local directory diagnosis returns `healthy`
- cache model-id diagnosis returns `warning` with offline hazard details and a resolved snapshot path
