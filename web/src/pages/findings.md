---
layout: ../layouts/Base.astro
title: Latest findings
description: Qwen4-35B-A3B on an RTX 3060, and the first round of web page building tasks.
---
# Latest findings (15 December 2026)

RTX 3060 12 GB capped at 110 W, 128 GB system RAM, Ollama 0.40.21. These are early results from small test sets.

## Qwen4-35B-A3B runs on this machine

The official Ollama build (`qwen4:35b-a3b`, about 37 GB) loads, with most of it in system RAM. It passed the 32K context check 4 of 4 at 32.2 tokens per second.

| Test | Qwen4-35B-A3B | Qwen3.6-35B-A3B q4_K_M |
|---|---|---|
| T1/T2 tasks | 9/9 | 9/9 |
| Code languages | 11/12 | 10/12 |
| Summarize and categorize | 54/54 | 52/54 |
| Tool calling | 9/9 | 9/9 |

The Qwen3.6 numbers were recorded at 115 W, not 110 W, so do not compare speeds between the two. A gap of one or two tasks is within noise.

## Building web pages (Qwen4 only, one attempt per task)

| Task | Hidden tests | Time | Lint errors / warnings | Security lint findings |
|---|---|---|---|---|
| Subnet splitter | 7/10 | 5.2 min | 6 / 22 | 13 |
| Repository health dashboard | 6/6 | 2.8 min | 2 / 6 | 5 |
| Article review page | not scored by tests | 3.0 min | 0 / 0 | 0 |

- The splitter has a real math bug: for /24, /12 and /26 it counts the network and broadcast addresses as usable.
- No page made an external request, threw a script error or scrolled sideways.
- Accessibility checks still found contrast and landmark problems.
- Security lint findings are warnings to review, not confirmed holes. Semgrep reported nothing.

## New limits for every test

Tests now start at 32K context and allow at least 16K output tokens. Models that cannot meet this are retired. `qwen3.6:35b-a3b-UD-IQ4_XS` under LM Studio was removed: 10.8 tokens per second at 32K, below the 15 floor.

## Not finished

- The web tasks have not been run on the other models, or repeated three times.
- Inkling-2-Mini failed the 32K check with an empty reply. The check's short output budget is the likely cause, so it is not retired.
- Qwen4 under llama.cpp (smaller quantizations and the engram options) has not been run.
