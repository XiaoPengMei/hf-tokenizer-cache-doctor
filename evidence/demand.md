# Demand evidence

- Primary demand signal: `https://github.com/huggingface/transformers/issues/44843`
- Problem repeated in the active project brief: local/offline tokenizer loads fail in ways that are hard to separate into missing artifacts vs cache/repo-id behavior.
- This repo answers that demand with a deliberately small local-only CLI doctor instead of a broader Hub client.
