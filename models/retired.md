# Retired models

On 2026-12-04 and 2026-12-05 the lead removed these models from the test machine to cut the field. They are not part of later test rounds. "Retired" means dropped from this project's testing; it says nothing about whether the publisher still supports or has replaced a model.

- Their raw records in `results/` and their pages on the site are kept. Scores of the models removed on 2026-12-04 come from fewer tests than the active models have, so do not compare their totals directly.
- Some scorer bugs were fixed on 2026-12-04 and stored summary and consulting-case answers were re-scored: date order and special characters in summaries, one forbidden-date pattern, and one case that could not reach its maximum. Still not fixed: some `gpt-oss` short-test answers are blank because of the answer budget. A retired model gets no new runs unless it is downloaded again.
- Community uploads may not stay available for download.

## Removed 2026-12-04

| Model | Why it was retired (first seven rows: the earlier published round; last row: the new context test) |
|---|---|
| `gemma4:12b-it-q8_0` | No clear quality gain over the 4-bit build (one task better on invented items, one worse on code), and about 5 times slower in the short test because it does not fit on the GPU. |
| `gemma4:12b-it-qat` | Redundant: same scores as the 4-bit build, but slower. |
| `granite4:7b-a1b-h` | Cheap but unreliable in agent loops; no advantage over the keepers. |
| `qwen2.5-coder:14b` | Calls tools as plain text, so structured tool calling fails; older with 32K context. |
| `hir0rameel/qwen-claude:latest` | Community build that refuses benign prompts and trails the others. |
| `eriktonon/qwen3.6-moe-uncensored:latest` | Faster than its base and refused one prompt fewer, but clearly weaker on invented items (1 of 3 against 3 of 3) and slightly on tools, at a lower-precision quantization. |
| `eriktonon/gemma4-uncensored:latest` | No benefit: the base model already answered every benign prompt, and this scored lower. |
| `hf.co/LiquidAI/LFM2.5-2.6B-GGUF:Q8_0` | Added and tested only in the effective context test: it answered 20 of 40 unanswerable questions with about 4k tokens of text and passed neither size tried (about 4k and 16k). This is a recent release dropped on that one test alone; its coding and tool use were not tested beyond a short smoke check. It has no page on the site. See `docs/model-reviews-v2.md`. |

## Removed 2026-12-05, after the second round

None of these led the second round outright on any measure (`results/v2/`, 115 W). The tests are small, often one task apart, so read this as a choice about where to spend testing time, not proof that a model is bad. The round's leaders scored 9/9 on tools, 9/9 on Python and Terraform, 10 or 11 of 12 on other languages (Go, Rust, PowerShell, AutoHotkey) and 52 or 53 of 54 on summaries and sorting, though not all on the same model.

| Model | Tools | Python and Terraform | Other languages | Summaries and sorting | Why it was retired |
|---|---|---|---|---|---|
| `nemotron-3.5-lightning:30b-a3b` | 9/9 | 6/9 | 7/12 | 49/54 | Lowest on other languages and tied lowest on summaries; the Terraform task failed all three times. Its long-context claim was not tested in the new context test. |
| `qwen3-coder:30b-a3b-q4_K_M` | 7/9 | 6/9 | 9/12 | 50/54 | A coder-tuned model that did not lead on code; two tool tasks failed and the Terraform task failed all three times. |
| `granite4:32b-a9b-h` | 9/9 | 6/9 | 9/12 | 52/54 | Good on tools and summaries, but the Terraform task failed all three times and nothing set it apart. |
| `hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:QAD-Q2_K_L` | 8/9 and 8/9 | 6/9 and 6/9 | 9/12 and 8/12 | 49/54 and 52/54 | Scores given for the standard and vendor sampling settings. It also passed no step of the effective context test under either. It has no page on the site. See `docs/model-reviews-v2.md`. |
| `hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_M` | 9/9 | 9/9 | 10/12 | 52/54 | Redundant: the same four totals as `qwen3.6:35b-a3b-q4_K_M`, which is kept because it also has effective context test results. The Unsloth build was not put through that test. |

## Removed 2026-12-10

| Model | Tools | Python and Terraform | Other languages | Summaries and sorting | Why it was retired |
|---|---|---|---|---|---|
| `gpt-oss:20b` | 7/9 | 9/9 | 9/12 | 50/54 | No quality lead in the second round: lowest on tools with Qwen3-Coder, near lowest on planted-pattern insight (8%). Its edge was speed on long inputs (viable 128k, about 105 s at 128k, 45 s at 64k), which `qwen3.5:9b` matches. Its "hold" verdict was never resolved: it was not retested with higher reasoning effort, so its scores may be understated. The Mac MLX build `gpt-oss:20b-mlx-mxfp4` is a separate model and is not affected. |

Models with a "hold" verdict that are not listed here are still active.

## Removed 2026-12-15: below the 32K context / 16K output floor

| Model | Why |
|---|---|
| `qwen3.6:35b-a3b-UD-IQ4_XS-lmstudio` | At 32K it generated 10.8 tok/s, under the 15 tok/s floor. The llama.cpp and Ollama builds of the same model pass. |
