# Release notes

## Scope

`hf-tokenizer-cache-doctor` is intentionally local-only in v1. It inspects either a local directory or a locally cached model id and reports artifact health, offline hazards, and a local-files-only smoke command. Cache-mode output now prefers resolved snapshot paths and labels repo-id fallback commands as less deterministic when cache resolution is incomplete.

## Release-ready checklist

- [x] independent child repo created at `part-time/hf-tokenizer-cache-doctor`
- [x] own Python package with `src/` layout and console script
- [x] fixture-driven tests for healthy and failing layouts
- [x] coverage includes missing local path, missing `tokenizer_config.json`, and missing cache entry cases
- [x] README and evidence files included
- [x] local install verified
- [x] no commit created
- [x] no push performed
