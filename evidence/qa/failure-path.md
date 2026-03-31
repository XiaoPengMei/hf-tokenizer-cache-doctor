# Failure path QA

Verified locally:

```bash
python3 -m hf_tokenizer_cache_doctor doctor tests/fixtures/local/missing-config
python3 -m hf_tokenizer_cache_doctor doctor tests/fixtures/local/missing-tokenizer-config --json
python3 -m hf_tokenizer_cache_doctor doctor ./tests/fixtures/local/does-not-exist
python3 -m hf_tokenizer_cache_doctor doctor acme/not-cached --cache-dir tests/fixtures/cache/healthy --json
python3 -m hf_tokenizer_cache_doctor doctor acme/missing-ref --cache-dir tests/fixtures/cache/missing-ref --json
python3 -m hf_tokenizer_cache_doctor doctor acme/missing-snapshot --cache-dir tests/fixtures/cache/missing-snapshot --json
```

Expected outcome:

- missing local `config.json` returns a broken verdict
- missing local `tokenizer_config.json` returns a broken verdict
- clearly path-like missing targets fail as local-path errors instead of being reinterpreted as model ids
- cache model id with no local cache entry returns `cache_entry_missing`
- cache model id with no `refs/main` returns `revision_ref_missing`
- cache model id whose ref points to a missing snapshot returns `snapshot_missing`
- cache-mode smoke output uses the resolved snapshot path when available and labels repo-id fallback commands as less deterministic when cache resolution is incomplete
