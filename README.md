# hf-tokenizer-cache-doctor

`hf-tokenizer-cache-doctor` is a deliberately small local Python CLI for one narrow problem: explain why a tokenizer load will or will not work from a local folder or an already-populated Hugging Face cache entry, without touching the network.

The v1 CLI stays intentionally minimal:

```bash
hf-tokenizer-cache-doctor doctor <target>
hf-tokenizer-cache-doctor doctor <target> --json
hf-tokenizer-cache-doctor doctor <model-id> --cache-dir tests/fixtures/cache/healthy
python -m hf_tokenizer_cache_doctor doctor <target>
```

## Supported input modes in v1

- an existing local directory
- a Hugging Face-style model id resolved only against a local cache layout

The cache path resolution stays local-only. The doctor does not download files, query the Hub, or use `transformers` loading as the main diagnosis path.

## What the doctor reports

For each target it emits:

- input
- mode
- resolved path
- revision
- artifact presence for tokenizer/config files
- risk flags and detailed findings
- verdict (`healthy`, `warning`, or `broken`)
- one `AutoTokenizer.from_pretrained(...)` smoke command with `local_files_only=True`

For cache-model-id mode, the doctor prefers the resolved local snapshot path when it can resolve one. If the cache entry is incomplete, it falls back to an explicitly labeled less-deterministic repo-id smoke command.

The local checks cover these classes in v1:

- missing `tokenizer_config.json`
- missing `config.json`
- no tokenizer assets
- slow-only tokenizer assets
- cache entry missing
- revision ref missing
- snapshot missing
- repo-id/offline hazard for cache-mode loads
- remote-code hazard signals when `auto_map` is present in local config files

## Out of scope

- downloading models
- Hugging Face API or Hub lookups
- a general Transformers debugger
- automatically repairing broken caches or model folders
- diagnosing arbitrary file formats outside the documented local artifact set

## Local install

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
```

## Fixture-driven examples

Healthy local folder:

```bash
hf-tokenizer-cache-doctor doctor tests/fixtures/local/healthy-fast
```

Healthy cache lookup resolved from a local cache root only:

```bash
hf-tokenizer-cache-doctor doctor acme/healthy-tokenizer --cache-dir tests/fixtures/cache/healthy --json
```

Broken local folder with missing config:

```bash
hf-tokenizer-cache-doctor doctor tests/fixtures/local/missing-config --json
```

Missing local path that should not be treated as a model id:

```bash
hf-tokenizer-cache-doctor doctor ./tests/fixtures/local/does-not-exist
```

## Verification commands

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/hf-tokenizer-cache-doctor doctor tests/fixtures/local/healthy-fast --json
```

The test suite and examples use only local fixtures. No network access is required.

## Project structure

- `src/hf_tokenizer_cache_doctor/doctor.py` - diagnosis model and local inspection logic
- `src/hf_tokenizer_cache_doctor/cli.py` - single CLI entrypoint
- `tests/fixtures/local/` - healthy and failing folder layouts
- `tests/fixtures/cache/` - healthy and broken local cache layouts
- `evidence/` - demand, scorecard, QA, and release notes
