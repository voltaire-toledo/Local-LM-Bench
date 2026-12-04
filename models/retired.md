# Retired models

On 2026-12-04 the lead removed these models from the test machine to cut the field. They are not part of later test rounds. "Retired" means dropped from this project's testing; it says nothing about whether the publisher still supports or has replaced a model.

- Their raw records in `results/` and their pages on the site are kept. Scores come from fewer tests than the active models have, so do not compare totals directly.
- Some scorer bugs were fixed on 2026-12-04 and stored summary and consulting-case answers were re-scored: date order and special characters in summaries, one forbidden-date pattern, and one case that could not reach its maximum. Still not fixed: some `gpt-oss` short-test answers are blank because of the answer budget. A retired model gets no new runs unless it is downloaded again.
- Community uploads may not stay available for download.

| Model | Why it was retired (first seven rows: the earlier published round; last row: the new context test) |
|---|---|
| `gemma4:12b-it-q8_0` | No clear quality gain over the 4-bit build (one task better on invented items, one worse on code), and about about 5 times slower in the short test because it does not fit on the GPU. |
| `gemma4:12b-it-qat` | Redundant: same scores as the 4-bit build, but slower. |
| `granite4:7b-a1b-h` | Cheap but unreliable in agent loops; no advantage over the keepers. |
| `qwen2.5-coder:14b` | Calls tools as plain text, so structured tool calling fails; older with 32K context. |
| `hir0rameel/qwen-claude:latest` | Community build that refuses benign prompts and trails the others. |
| `eriktonon/qwen3.6-moe-uncensored:latest` | Faster than its base and refused one prompt fewer, but clearly weaker on invented items (1 of 3 against 3 of 3) and slightly on tools, at a lower-precision quantization. |
| `eriktonon/gemma4-uncensored:latest` | No benefit: the base model already answered every benign prompt, and this scored lower. |
| `hf.co/LiquidAI/LFM2.5-2.6B-GGUF:Q8_0` | Added and tested only in the effective context test: it answered 20 of 40 unanswerable questions with about 4k tokens of text and passed neither size tried (about 4k and 16k). This is a recent release dropped on that one test alone; its coding and tool use were not tested beyond a short smoke check. It has no page on the site. See `docs/model-reviews-v2.md`. |

Models with a "hold" verdict, or recommended for removal but not yet retested, are still active.
