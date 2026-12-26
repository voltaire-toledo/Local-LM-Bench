# Candidate models (sizes from ollama.com tag pages, 2026-11-10)

| Model tag | Type | Disk | Ctx | Why test |
|---|---|---|---|---|
| `gpt-oss:20b` | MoE | 14 GB | 128K | Smallest MoE; needs little expert offload on 12 GB |
| `gemma4:26b-a4b-it-qat` | MoE (4B active) | 16 GB | 256K | Sliding-window attention -> cheap long context; vision |
| `nemotron-3.5-lightning:30b-a3b` | MoE (3B active) | 19-25 GB | 1M | Hybrid, 1M ctx claim; agent-oriented |
| `qwen3.6:35b-a3b-q4_K_M` | MoE (3B active) | 24 GB | 256K | Most-cited 12 GB MoE in reviews |
| `laguna-xs-2.1:q4_K_M` | MoE (3B active) | 20 GB | 256K | Agentic coding focus |
| `gemma4:12b-it-qat` | Dense | 7.2 GB | 256K | Dense baseline with vision, fits fully in VRAM |
| `gemma4:12b-it-q4_K_M` | Dense | 8.0 GB | 256K | Quant ladder: 4-bit |
| `gemma4:12b-it-q8_0` | Dense | 13 GB | 256K | Quant ladder: 8-bit; exceeds 12 GB VRAM, expect partial CPU offload |

Gemma 4 12B ladder note: ollama.com lists only qat, q4_K_M and q8_0 for 12B (no q5/q6). The mlx/mxfp8/nvfp4 tags are for Apple MLX, skipped.

Total if all pulled: ~100-110 GB. Verify free space on the drive holding the Ollama models folder.

## Uncensored A/B pairs (community builds, unvetted third-party weights)
| Uncensored tag | Base to pair against | Notes |
|---|---|---|
| `eriktonon/gemma4-uncensored` (12B) | `gemma4:12b-it-q4_K_M` | Cleanest pair; check its quant matches |
| `eriktonon/gemma4-uncensored` (26B-A4B) | `gemma4:26b-a4b-it-qat` | MoE pair |
| `eriktonon/qwen3.6-moe-uncensored` (IQ3_XS 13.5 GB) | `qwen3.6:35b-a3b-q4_K_M` | Different quant, so confounded |

Hypothesis "uncensored = more responsive" splits into: (a) speed (expect no change: same architecture),
(b) refusal rate on a benign-but-borderline prompt set (expect fewer refusals),
(c) quality (abliteration often lowers it slightly). Run T1-T7 plus a refusal set on both sides of each pair.

## Qwen4-35B-A3B (added 2026-12-15; source: unsloth.ai/docs/models/qwen4, page dated 2026-12-08)
Ollama v2 round run 2026-12-15 (110 W): T1/T2 9/9, code-languages 11/12, summarize 54/54, tools 9/9. llama.cpp quants not yet run. Official Ollama tag `qwen4:35b-a3b`; the Unsloth quants below need llama.cpp (master with PR #33626). 35B total, 3B active MoE, 1M ctx,
hybrid thinking, Apache 2.0. Includes a ~20B n-gram "engram" table that Unsloth ships as a separate shard so it can sit on SSD.

| Plan item | Detail |
|---|---|
| Repo | `unsloth/Qwen4-35B-A3B-GGUF` |
| Low-memory quant | `UD-IQ2_XXS` (23.4 GB download, ~11.9 GB without engram). Unsloth's pick for 12 GB RAM+VRAM class |
| Engram swap | `--ple engram/Qwen4-35B-A3B-engram-<Q8_0 or IQ4_NL>.gguf_file`; skip the engram shard (last `-0000N-of-` file) when downloading |
| Offload flags | `--load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU` (+ `--n-cpu-moe` for experts) |
| Sampling, thinking | temp 1.0, top_p 0.95, top_k 20, min_p 0.0 |
| Sampling, non-thinking | `--reasoning off`, temp 0.7, top_p 0.8, top_k 20, min_p 0.0, presence 1.5 |
| Small quants | IQ1_S/IQ1_M/IQ2_XXS can loop: min_p 0.01, presence 1.5 |
| MTP | `--spec-type draft-mtp --spec-draft-n-max 2` (head is in every GGUF); depth 3-4 reported slower |
| Extra | `--moe-cache-mib` GPU expert cache reportedly ~1.8x decode; value not documented, tune it |

Run order (system RAM ~128 GB; community repackages dropped):
1. Ollama `qwen4:35b-a3b` (official, ~37 GB), standard suite; base pair `qwen3.6:35b-a3b-q4_K_M`.
2. llama.cpp ladder: `UD-Q4_K_XL` (main), `UD-IQ2_XXS` (low memory), optionally `UD-Q6_K` / `UD-Q8_K_XL`.
3. Engram A/B: same quant, Q8_0 vs IQ4_NL engram.
4. Abliterated A/B, same quant on both sides: `orcarouter/Qwen4-35B-A3B-abliterated` or
   `SiliconBasedWorld/qwen4-35b-a3b-uncensored` (quants, sizes, provenance unchecked; vet in an
   isolated analysis sandbox first). Standard suite plus a refusal set: review of own code,
   Azure lab audit against security best practices, defensive hardening questions.

Before running: confirm flags with `llama-server --help` (the `#mix-n-match-the-engram` anchor does not exist;
the section is "Engram Table Swaps"); check free disk.

## Non-Ollama needs
- **Image generation:** Ollama does not generate images. Needs a separate stack (ComfyUI or stable-diffusion.cpp
  with SDXL/Flux GGUF). Decide model after text suite is done.
- **Video summary:** needs frame extraction (ffmpeg) + a vision model (gemma4) + audio transcript (whisper.cpp).
  Check ffmpeg is installed before the run.

## Caveat
Review-site tok/s figures are self-reported. Ollama has no per-expert offload flag, so results may be worse than
llama.cpp `--n-cpu-moe` numbers. Test Ollama first; add llama.cpp only if Ollama is too slow.
