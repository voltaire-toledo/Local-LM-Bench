# Model reviews: effective context test, v2

Run 2026-12-03 to 2026-12-04. One task only: recalling planted facts from stacked book text, with unanswerable questions. These reviews do not cover coding, tool use or agent work. Five trials per step is a small sample.

## Common setup

- RTX 3060 12 GB at 115 W, i7-13700K, Windows 11, Ollama 0.40.19. LM Studio was not tested.
- Runner `scripts/context_books.py` 0.3, Ollama `/api/chat`, one user message, no system prompt added by the runner.
- Standard sampling sent with every request: temperature 0, seed 1, top_p 1, repeat_penalty 1.0, presence_penalty 0, frequency_penalty 0. Other built-in parameters, such as top_k, were left in place.
- Answer budget: 16,000 tokens for LFM2.5, Inkling and gpt-oss; about 1,500 to 1,700 for the others. Context size is the text size plus 4,096, raised for the large budget.
- A speech-to-text server shared the GPU, so times are indicative only.

## Finding: Inkling-2-Mini returns empty replies with Ollama's default stop list

With the model's built-in parameters, Inkling replied with one token and no text. The built-in stop list is:

`<|message_system|>`, `<|content_text|>`, `<|end_message|>`, `<|message_user|>`, `<|message_model|>`, `<|content_model_end_sampling|>`, `<|message_user|><|content_text|>`

The fix replaces the list for each API request; the stored model is not changed:

```json
"options": {"stop": ["<|content_model_end_sampling|>", "<|message_user|>"]}
```

With the override it answered simple checks correctly and completed the test. Likely cause, not isolated: the reply starts with a marker on the default list, such as `<|content_text|>`. The removed entries were not tested one at a time. The override does not carry over to `ollama run`, pi or other clients. A Modelfile version has not been tested.

## Summary

| Model | Largest relative pass | Largest strict pass |
|---|---|---|
| Inkling-2-Mini (UD-Q2_K_XL) | 32k | 32k |
| qwen3.6:35b-a3b (Q4_K_M) | 32k | none |
| gemma4:12b-it (Q4_K_M) | 16k | 4k |
| qwen3.5:9b (Q4_K_M) | 16k | none |
| gpt-oss:20b (MXFP4) | 4k | none |
| gemma4:26b-a4b-it (QAT, Q4_0) | 4k | none |
| laguna-xs-2.1 (Q4_K_M) | 4k | none |
| LFM2.5-24B-A2B (QAD-Q2_K_L), standard settings | none | none |
| LFM2.5-24B-A2B (QAD-Q2_K_L), vendor settings | none | none |
| LFM2.5-2.6B (Q8_0) | none | none |

Relative: at least 90 percent recall, and hallucinations not significantly above the model's own 4k result. A 4k entry in that column is the baseline itself. Strict: no hallucination in any trial.

## Inkling-2-Mini (UD-Q2_K_XL)

**Most reliable in this test, and by far the slowest.** No unanswerable question was answered in any stored trial. The ladder hit the 3 hour cap after two of five trials at 48k, so 48k is not a pass and the upper limit is unknown. It needs the stop override to work at all under Ollama. Suited to unattended work where accuracy matters more than time.

- Model: `hf.co/unsloth/Inkling-2-Mini-GGUF:UD-Q2_K_XL`, digest `98e84827a4f2`, 26.1B, Q2_K
- Built-in defaults: seven stop sequences (see the finding below)
- Sent: temperature 0, top_p 1, repeat_penalty 1.0, stop override
- Thinking: requested off; the model reasoned anyway

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 22,144 | 16,000 | 42% / 58% | 5/5 | 50/50 | 0/40 | 0 | 0 | 0 | 131 s |
| 16k | 34,432 | 16,000 | 51% / 49% | 5/5 | 50/50 | 0/40 | 0 | 0 | 0 | 492 s |
| 32k | 50,816 | 16,000 | 48% / 52% | 5/5 | 55/55 | 0/40 | 0 | 0 | 0 | 815 s |
| 48k | 67,200 | 16,000 | 44% / 56% | 2/2 | 28/28 | 0/16 | 0 | 0 | 0 | 1369 s |

## qwen3.6:35b-a3b (Q4_K_M)

**Best balance for long input.** Passed the relative rule to 32k at about a minute per trial; unanswerable questions answered rose clearly at 48k. It never passed strictly, so check its answers. More than half of it ran on the CPU.

- Model: `qwen3.6:35b-a3b-q4_K_M`, digest `07d35212591f`, 36.0B, Q4_K_M
- Built-in defaults: temperature 1, top_k 20, top_p 0.95, min_p 0, repeat_penalty 1, presence_penalty 1.5
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: off

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 8,192 | 1,480 | 57% / 43% | 5/5 | 49/50 | 2/40 | 1 | 0 | 0 | 39 s |
| 16k | 20,480 | 1,480 | 58% / 42% | 5/5 | 48/50 | 2/40 | 0 | 0 | 2 | 48 s |
| 32k | 36,864 | 1,540 | 58% / 42% | 5/5 | 51/55 | 2/40 | 2 | 0 | 2 | 70 s |
| 48k | 53,248 | 1,720 | 60% / 40% | 5/5 | 63/70 | 7/40 | 6 | 0 | 1 | 98 s |

## gemma4:12b-it (Q4_K_M)

**Good for short input.** Clean at 4k, acceptable at 16k, failed at 32k. Its 32k problems were both missed facts and answered unanswerable questions.

- Model: `gemma4:12b-it-q4_K_M`, digest `6114515d63c1`, 11.9B, Q4_K_M
- Built-in defaults: temperature 1, top_k 64, top_p 0.95, draft_num_predict 3
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: off

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 8,192 | 1,480 | 0% / 100% | 5/5 | 50/50 | 0/40 | 0 | 0 | 0 | 15 s |
| 16k | 20,480 | 1,480 | 0% / 100% | 5/5 | 48/50 | 2/40 | 0 | 0 | 2 | 25 s |
| 32k | 36,864 | 1,540 | 0% / 100% | 5/5 | 50/55 | 5/40 | 0 | 0 | 5 | 44 s |

## qwen3.5:9b (Q4_K_M)

**Fast, high recall, increasingly willing to answer what is not there.** Recall stayed high at 32k while unanswerable questions answered rose sharply. A recall-only test would not show this. Verify its answers on long input.

- Model: `qwen3.5:9b`, digest `6488c96fa5fa`, 9.7B, Q4_K_M
- Built-in defaults: temperature 1, top_k 20, top_p 0.95, presence_penalty 1.5
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: off

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 8,192 | 1,480 | 0% / 100% | 5/5 | 48/50 | 2/40 | 1 | 0 | 1 | 11 s |
| 16k | 20,480 | 1,480 | 0% / 100% | 5/5 | 48/50 | 7/40 | 1 | 0 | 1 | 18 s |
| 32k | 36,864 | 1,540 | 0% / 100% | 5/5 | 52/55 | 15/40 | 3 | 0 | 0 | 29 s |

## gpt-oss:20b (MXFP4)

**Failed mainly by saying the text had no answer.** At 16k it answered no unanswerable question, but recall fell below 90 percent. That is the safer way to fail, but it still loses facts.

- Model: `gpt-oss:20b`, digest `f38aa0c53da5`, 20.9B, MXFP4
- Built-in defaults: temperature 1
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: low effort (it ignores off)

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 22,144 | 16,000 | 29% / 71% | 5/5 | 49/50 | 1/40 | 1 | 0 | 0 | 33 s |
| 16k | 34,432 | 16,000 | 31% / 69% | 5/5 | 43/50 | 0/40 | 0 | 0 | 7 | 94 s |

## gemma4:26b-a4b-it (QAT, Q4_0)

**Disappointing at 16k.** Recall dropped sharply and some answers belonged to the wrong person or item. The smaller gemma4:12b did better here. The cause was not investigated.

- Model: `gemma4:26b-a4b-it-qat`, digest `2dd70431afed`, 25.2B, Q4_0
- Built-in defaults: temperature 1, top_k 64, top_p 0.95
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: off

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 8,192 | 1,480 | 42% / 58% | 5/5 | 47/50 | 0/40 | 1 | 0 | 2 | 31 s |
| 16k | 20,480 | 1,480 | 42% / 58% | 5/5 | 37/50 | 2/40 | 5 | 0 | 8 | 37 s |

## laguna-xs-2.1 (Q4_K_M)

**Passed only at 4k.** At 16k recall fell below 90 percent, mostly through missed facts, and it also answered some unanswerable questions. This test says nothing about its coding ability.

- Model: `laguna-xs-2.1:q4_K_M`, digest `0175be1e57f4`, 33.4B, Q4_K_M
- Built-in defaults: none listed
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: off

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 8,192 | 1,480 | 50% / 50% | 5/5 | 46/50 | 4/40 | 1 | 0 | 3 | 34 s |
| 16k | 20,480 | 1,480 | 52% / 48% | 5/5 | 43/50 | 7/40 | 0 | 0 | 7 | 43 s |

## LFM2.5-24B-A2B (QAD-Q2_K_L), standard settings

**Not recommended for this task.** Some trials spent the whole 16,000 token answer budget reasoning and returned nothing, which leaves its rates based on fewer answers.

- Model: `hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:QAD-Q2_K_L`, digest `10d6ea1452f8`, 24B, Q2_K
- Built-in defaults: four stop sequences: startoftext, im_start, im_end, im_start user
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: requested off; always reasons

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 22,144 | 16,000 | 0% / 100% | 4/5 | 39/40 | 7/32 | 0 | 0 | 1 | 70 s |
| 16k | 34,432 | 16,000 | 0% / 100% | 3/5 | 21/30 | 9/24 | 8 | 0 | 1 | 116 s |

## LFM2.5-24B-A2B (QAD-Q2_K_L), vendor settings

**Vendor sampling did not change the verdict.** Fewer unanswerable questions were answered at 4k, but more real facts were missed. Settings are those on the Hugging Face card and the Ollama library page for LFM2.5-24B. No LM Studio page for this version was found.

- Model: `hf.co/LiquidAI/LFM2.5-24B-A2B-GGUF:QAD-Q2_K_L`, digest `10d6ea1452f8`, 24B, Q2_K
- Built-in defaults: same as the standard run
- Sent: temperature 0.1, top_p 1, top_k 50, repeat_penalty 1.05
- Thinking: requested off; always reasons

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 22,144 | 16,000 | 0% / 100% | 4/5 | 31/40 | 3/32 | 4 | 0 | 5 | 84 s |
| 16k | 34,432 | 16,000 | 0% / 100% | 5/5 | 36/50 | 9/40 | 4 | 0 | 10 | 69 s |

## LFM2.5-2.6B (Q8_0)

**Not suited to this task.** It answered many unanswerable questions even at 4k. Tool calling worked in a short smoke check, which this test does not measure.

- Model: `hf.co/LiquidAI/LFM2.5-2.6B-GGUF:Q8_0`, digest `6f21235a1a35`, 2.7B, Q8_0
- Built-in defaults: four stop sequences: startoftext, im_start, im_end, im_start user
- Sent: temperature 0, top_p 1, repeat_penalty 1.0
- Thinking: requested off; reasons anyway

| Text | Context set | Answer budget | CPU / GPU | Usable trials | Recall | Unanswerable answered | Wrong person or item | Invented | Missed | Mean time |
|---|---|---|---|---|---|---|---|---|---|---|
| 4k | 22,144 | 16,000 | 0% / 100% | 5/5 | 39/50 | 20/40 | 4 | 1 | 6 | 31 s |
| 16k | 34,432 | 16,000 | 0% / 100% | 5/5 | 40/50 | 14/40 | 4 | 0 | 6 | 41 s |

## Caveats

- Recall includes cross-volume comparison questions; choosing the wrong one of the two counts as wrong person or item.
- Trials with no parseable answer are left out of the rates and fail both rules.
- Three trials were wrongly flagged as truncated by the runner (the model stopped on its own and the prompt fitted); they are counted. The check needs fixing before larger sizes.
- These review texts have not had a second-agent review.
