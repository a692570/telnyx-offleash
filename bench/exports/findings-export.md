# Telnyx voice agent — investigation data export


> **Redacted export.** All phone numbers replaced with fixed 555-0100 placeholders (harness and agent legs kept distinct). Ephemeral Telnyx call IDs are left as-is (dead after the call). Un-redacted originals live in `bench/data/` (harness) and the local session scratchpad.

_Generated 2026-07-01T23:14:34.537163+00:00_

## Key findings

- Google is the ONLY Telnyx Call Control STT engine that forwards interim transcripts (empirically confirmed).
- Telnyx docs are unreliable on interims: they claim Soniox supports them; it forwards zero.
- Barge-in floor is Google's ~1.1s first-interim; you cannot engine-swap under it on Call Control.
- Endpointing engines (Flux, Soniox) fragment caller speech because the agent keys end-of-turn off is_final.
- LLM choice does NOT affect barge-in latency (onset->interim->stop is STT + our code + leg stop).
- Claude Haiku 4.5 is a strong voice LLM: TTFT ~0.8-1.1s, correct tool-calling, natural tone.

## 1. Measured barge-in latency — Google STT (the only measured config)

Only Google produces measurable latency (interims + harness-injected onset). Pooled across real PSTN harness runs.

**With validation samples (N=34):**

| component (ms) | N | min | median | p95 | p99 | max |
|---|---|---|---|---|---|---|
| TOTAL (onset->stop) |  34 | 928 | 1328 | 2236 | 2937 | 3237 |
| onset->first interim (STT) |  34 | 708 | 1093 | 2091 | 2602 | 2777 |
| interim->stop issued (our code) |  35 | 1 | 1 | 2 | 2 | 2 |
| stop issued->speak.ended (leg) |  34 | 69 | 203 | 537 | 625 | 656 |

_(Official runs only: N=32, median 1328 ms.)_

## 2. STT engine interim support (empirical vs Telnyx docs)

| engine | model | docs say interim? | actual interim? | barge fires on | fragmentation | verdict |
|---|---|---|---|---|---|---|
| Google | (default) | yes | YES | interim | no | ONLY working interim engine; the measured floor |
| Soniox | soniox/stt-rt-v4 | yes (claimed) | NO (0) | final | severe (mid-word) | docs wrong; worst tested |
| Deepgram | nova-3 | not stated | NO (0) | final | pause-dependent | finals only; slower than Google |
| Deepgram | flux | not stated | none observed | final | yes (native turn-detection) | barge works but finals-based; fragments turns |

## 3. Per-config validation calls (evidence)

| config | STT | LLM | calls | barges | interims(debug) | finals | TTFT ms |
|---|---|---|---|---|---|---|---|
| Deepgram flux | Deepgram/flux | Kimi (K2.5/2.6) | 3 | 4 | 0 | 6 | 607,386,378,494,328 |
| Deepgram nova-3 | Deepgram/nova-3 | Kimi (K2.5/2.6) | 1 | 1 | 0 | 5 | 558,765,477,1633,1466 |
| Soniox | Soniox/soniox/stt-rt-v4 | Kimi (K2.5/2.6) | 1 | 3 | 0 | 8 | 691,602,395,1318,557,599 |
| Google + Haiku 4.5 (pre-datefix) | Google/- | anthropic/claude-haiku-4-5 | 2 | 1 | 0 | 6 | 1028,868,917,945,765,1094,2708 |
| Google + Haiku 4.5 (datefix) | Google/- | anthropic/claude-haiku-4-5 | 0 | 0 | 0 | 0 | - |

Sample transcripts (shows fragmentation where present):

- **Deepgram flux**: 'Like a golf course.' | 'Yes. Hello. I was just' | 'Yeah. I was just trying to' | 'reserve a a table for tomorrow at 2.' | 'I can' | 'Thank you for'
- **Deepgram nova-3**: 'Yeah. Hi. I was just trying to reserve a table for tomorrow.' | 'Can we do 02:30?' | 'Actually, can we do 03:30?' | "That'll be 4 of us." | 'Can I do 03:30 instead?'
- **Soniox**: 'Uh, yeah. H' | 'i. I was trying to book a reservation for tom' | 'orrow at 2:30.' | " There'll be three of us." | ' Actually, there' | "'ll be four of us." | ' U' | 'h, John Cena.'
- **Google + Haiku 4.5 (pre-datefix)**: 'oh yeah' | ' trying to get a reservation for tomorrow' | ' I have a TPM' | ' uh 2 p.m.' | 'yeah this is trying to get a reservation for tomorrow for 3 people' | ' about 4 p.m.'

## 4. Bugs found & fixes

| issue | impact | status |
|---|---|---|
| System prompt omitted current date | 'tomorrow' booked as 2025-01-09 (wrong by ~18 months) | FIXED (added full date to prompt) |
| enable_thinking sent to all models | Kimi-only flag would break Anthropic/OpenAI models | FIXED (scoped to moonshotai/*) |
| Turn fragmentation on endpointing engines | caller speech split into partial turns; agent answers fragments | OPEN (affects Flux/Soniox/nova at pauses) |
| transcription_stop after hangup (90018) | cosmetic error line at teardown | benign / low priority |

## 5. LLM catalog (21 models on the account)

| model | context | rec_for_assistants | $in/$out per 1M |
|---|---|---|---|
| anthropic/claude-haiku-4-5 | 400000 | yes | 1.000000/5.000000 |
| google/gemini-2.5-flash | 400000 | yes | n/a |
| moonshotai/Kimi-K2.5 | 256000 | yes | 0.600000/3.000000 |
| moonshotai/Kimi-K2.6 | 262144 | yes | 0.665000/4.000000 |
| openai/gpt-4.1 | 400000 | yes | 2.000000/8.000000 |
| openai/gpt-4o | 400000 | yes | 2.500000/10.000000 |
| openai/gpt-5 | 400000 | yes | 1.250000/10.000000 |
| openai/gpt-5.1 | 400000 | yes | 1.250000/10.000000 |
| openai/gpt-5.2 | 400000 | yes | 1.750000/14.000000 |
| openai/gpt-5.4 | 400000 | yes | 2.500000/15.000000 |
| Qwen/Qwen3-235B-A22B | 32768 | yes | 0.600000/2.000000 |
| google/gemma-2b-it | 8192 | no | 0.200000/0.200000 |
| Groq/gpt-oss-120b | 400000 | no | n/a |
| meta-llama/Llama-3.3-70B-Instruct | 99000 | no | 0.600000/0.600000 |
| meta-llama/Meta-Llama-3.1-70B-Instruct | 99000 | no | 0.600000/0.600000 |
| meta-llama/Meta-Llama-3.1-8B-Instruct | 131072 | no | 0.200000/0.200000 |
| MiniMaxAI/MiniMax-M2.7 | 200000 | no | 0.210000/1.200000 |
| MiniMaxAI/MiniMax-M3-MXFP8 | 1000000 | no | 0.510000/2.040000 |
| openai/gpt-4o-mini | 400000 | no | n/a |
| zai-org/GLM-5.1-FP8 | 202752 | no | 0.980000/4.400000 |
| zai-org/GLM-5.2 | 1000000 | no | 1.400000/4.400000 |

## 6. Raw data index

**Measured (harness, structured JSONL):** bench/data/run1.jsonl, bench/data/run2.jsonl, bench/data/run3.jsonl, bench/data/validation.jsonl, bench/data/validation2.jsonl

**Validation call logs (scratchpad):** offleash-server.log, offleash-nova-debug.log, offleash-soniox-debug.log, offleash-haiku.log, offleash-haiku2.log
