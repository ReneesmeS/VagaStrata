# Benchmark

This page tells you how to measure an engine, and how to compare two builds, two settings, two engines or two
models. Use this procedure before a build becomes the daily build, and for each experiment in
[research](../research/README.md).

## Tools

- [`vaga/bench.py`](../vaga/bench.py) measures one setup: one run for each prompt length, greedy decoding.
  It appends one JSON line for each run to `research/data/bench.jsonl`.
  - Engine `strata`: one one-shot engine run for each prompt length, from the run config that the server reads.
  - Engine `llama`: one `llama-server` start, then one `/completion` for each prompt length (no prompt cache,
    exactly the asked number of tokens). The model's own tokenizer makes the prompt tokens.
- [`vaga/bench_ab.py`](../vaga/bench_ab.py) runs two setups in a balanced order (A, B, B, A, A, B) and prints the
  comparison.
- [`vaga/bench_compare.py`](../vaga/bench_compare.py) gives a table for two labels: the median speeds, the
  change, the 95% range of the change, the GPU peak temperature and the first token where the outputs differ.
- [`vaga/bench_warm.py`](../vaga/bench_warm.py) compares two setups on a warm server: sessions in a balanced
  order, several requests in each session, and the 95% range of the change. It writes one JSON line for each
  measured request to `research/data/bench_warm.jsonl`.
- The prompt is the start of [`vaga/bench/prompt.txt`](../vaga/bench/prompt.txt): 13,488 tokens of plain prose.
  Do not change this file. A changed prompt makes old results useless for comparison.

Each result line records: the write and read speed, the draft acceptance, the output token IDs, the peak RAM and
VRAM, the GPU temperature at the start and the peak, the mean SM clock, the free RAM and the Windows commit limit
at the start, and the machine.

## Run configs

- VagaStrata: the run config of [RUN.md](RUN.md).
- llama.cpp:

  ```json
  {"engine": "llama", "exe": "<llama.cpp folder>/llama-server.exe", "port": 8099,
   "args": ["-m", "<shard 1>", "--ctx-size", "262144", "--fit", "off", "--n-gpu-layers", "all", "--n-cpu-moe", "39",
            "--flash-attn", "on", "--cache-type-k", "q8_0", "--cache-type-v", "q8_0", "--ubatch-size", "512",
            "--threads", "6", "--parallel", "1", "--cache-ram", "0"]}
  ```

## Measure one setup

1. Stop all other model servers. Close large programs.
2. Run the benchmark. Give each build, setting, engine or model its own label:

   ```bat
   .venv\Scripts\python.exe vaga\bench.py --config <run config> --label <label> --prompt-tokens 512,4096
   ```

3. To remove an engine option, use `--drop-arg=--draft` (this one switches the DFlash2 drafter off). To set one, use
   `--set-arg=--max-context=131072`.
   To use another engine binary, use `--exe <exe>` and `--commit <commit of that build>`.

## Compare two setups

1. Run the balanced comparison. Write the paths with `/`:

   ```bat
   .venv\Scripts\python.exe vaga\bench_ab.py --a "--config <config A> --label <A>" --b "--config <config B> --label <B>" --runs 3 --prompt-tokens 4096
   ```

2. For two engines or two models, add `--pair prompt`. Then runs pair up by prompt length, not by options.
3. To make the table again later: `.venv\Scripts\python.exe vaga\bench_compare.py --a <A> --b <B>`.

## Compare two setups on a warm server

Use this procedure for a change of a few percent. Each run of `bench_ab.py` starts a cold engine. With 3 runs of
each setup, its 95% range of the write-speed change was 14 to 45 percentage points wide (EXP-0011, EXP-0013,
EXP-0015).

1. Stop all other model servers. Close large programs: each session needs about 24 GiB of free RAM at its start
   (see "Free RAM" below).
2. Run the comparison. Write the paths with `/`. Set the same RAM copy for both setups, so that the result does not
   depend on the free RAM: the size of the copy changes the write speed much (1.04 GiB more gave +19%,
   [EXP-0017](../research/EXP-0017-shared-gpu-memory.md)). With the KV cache in RAM (`--kv-resident`), the shared GPU
   memory limits the copy to about 13.1 GiB: then use a budget of 12 or less.

   ```bat
   .venv\Scripts\python.exe vaga\bench_warm.py --a "--config <config A> --label <A> --set-arg=--resident-budget-gib=14" --b "--config <config B> --label <B> --set-arg=--resident-budget-gib=14"
   ```

   The options of a setup are those of `bench.py`: `--exe`, `--commit`, `--drop-arg`, `--set-arg` and `--env`.
   To measure a run config as it is, leave the budget out in both setups, and start them with the same free RAM.
3. For a change of the expert cache, the RAM copy or the reads from the model file, add `--mixed`. Each request then
   has a text of another kind (prose, C++, docs, Python, JSON, CUDA) and another task. Without it, all requests have
   the same text, and the caches hold its experts after the first request. The texts are files of this repository:
   compare only sessions of one run.
4. To measure a start with less free RAM, add `--free-start-gib <N>`. The script holds RAM so that N GiB are free
   before each session.
5. For a change of a few percent, let both setups write the same words, because the speed of a drafter depends on the
   text. First record the words: run one session with `--env STRATA_DUMP_TOKENS_DIR=<folder>`. Then add
   `--env STRATA_FOLLOW_DIR=<folder>` to both setups, and keep the options of the requests the same. The engine then
   writes the recorded words, and the drafter still has to propose them. The 95% range of the write speed was then 1.3
   percentage points wide in one comparison and 15 in another one
   ([EXP-0034](../research/EXP-0034-engine-round-0.2.44.md)).
6. To make the table again later: `.venv\Scripts\python.exe vaga\bench_warm.py --compare <A> <B>`.
7. To run the comparison in three parts, use `--sessions 1` three times, and swap A and B in the second part. The
   sessions are then in the order A, B, B, A, A, B, and `--compare` joins the sessions of each label
   ([EXP-0020](../research/EXP-0020-draft-layer-1207.md)).

What the script does:

- A session starts the server from a copy of the run config, sends 2 warm-up requests, then 6 measured requests,
  and stops the server. The sessions run in the order A, B, B, A, A, B.
- Each request is a chat request (thinking off, temperature 0) with about 4,100 tokens of the benchmark prompt. The
  number of the request comes first, so the server reads the whole prompt each time. The answer stops at 128 tokens.
- The speeds come from the engine's own clock (the `timings` of the response).
- The unit of the comparison is the session, because the requests of one session are not independent (the expert
  cache and the draft costs adapt). The change is that of the mean of the session means, with its 95% range
  (Welch's t).

Resolution ([EXP-0016](../research/EXP-0016-warm-benchmark-resolution.md), an A/A comparison with 3 + 3 sessions):
the 95% range of the read speed was ±2.4%, that of the write speed −8.4 to +7.3%. So the warm benchmark shows a
read-speed change of about 2.5% or more. For the write speed it is not more precise than `bench_ab.py`: the write
speed falls about 7% from the first to the last request of a session.

Free RAM: a prompt reads the experts outside the RAM copy through the mapped model file, and free RAM falls by up to
their size [E]. With the KV cache in VRAM, free RAM fell to the 1.5 GiB limit of the RAM guard in a session with 19.9
GiB at the start (2026-12-06). With the KV cache in RAM, the lowest free RAM was 21.2 to 21.5 GiB below that at the
start ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). Since 2026-12-22, it was 5.2 GiB with 24.5 GiB at the start, and
3.5 GiB with 20.5 GiB ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)). The speed depends on the RAM copy, so
the script waits for 24 GiB of free RAM before each session (`--min-free-start-gib`), and stops when free RAM stays
lower.

## Read the results

- **Free RAM.** At the start, the RAM copy takes as many experts as fit in free RAM minus 5 GiB, and at most what the
  shared GPU memory allows (about 15 GiB with the KV cache in VRAM, 13.1 GiB with the KV cache in RAM). Compare only
  runs with about the same free RAM at start (`ram_available_gib_at_start`). When free RAM falls below 3.5 GiB during a
  session, the copy gets smaller; the engine log then says `the RAM copy gives RAM back`.
- **95% range.** A range that contains 0% shows no clear change. With 3 runs or sessions of each setup, the range
  is wide. An A/A comparison (the same setup as A and B) shows the resolution of a method.
- **Draft acceptance.** With a drafter, the speed depends on how many drafts the model accepts
  (`draft_accept_rate`). The accepted share changes with the text that the model writes.
- **Heat.** Each run starts at 55 C or cooler (`--cooldown-c`). Look at `gpu_temp_peak_c` and `sm_clock_mean_mhz`
  if a run is much slower than the others.
- **Other programs.** A run starts only when no other program uses the CPU or the GPU. The script waits, then it stops
  with "the machine is busy" and names the programs. During a run it adds up the CPU time and the RAM of the other
  programs (`other_cpu_pct`, `other_ram_grown_gib`; the work of Windows itself is not in them). Above 8% of the CPU or
  0.5 GiB of new RAM, the run gets the status `disturbed`. The script repeats it, at most two times, and the
  comparison leaves it out.
- **Output.** VagaStrata's output can change from run to run, also with greedy decoding; llama.cpp's does not.
  The adaptive tier and the draft policy cause it ([EXP-0010](../research/EXP-0010-quality-gate.md)). The same
  tokens are therefore not a check between VagaStrata builds, unless both runs use `--adapt-swaps 0` and no drafts.

## Check the output

A change that must not alter the output (for example, where the KV cache is kept): run `vaga/bench.py` for both setups
with a fixed setup, and compare the `output_sha1` of each prompt length. The fixed setup has no drafts, no
adaptive tier, no PCIe share, the same expert cache and no CPU share in prompt reading
([EXP-0019](../research/EXP-0019-kv-in-ram.md)):

```bat
.venv\Scripts\python.exe vaga\bench.py --config <run config> --label <label> --prompt-tokens 4096 --drop-arg=--draft --set-arg=--suffix-draft=0 --set-arg=--adapt-swaps=0 --set-arg=--pcie-frac=0 --set-arg=--expert-cache=64 --env STRATA_PREFILL_CPU_SHARE=0
```

`--drop-arg=--draft` switches DFlash2 off; its other options then do nothing. With the draft layer, drop `--mtp`. Keep
`--spec`: a native pack needs it, also without drafts.

`vaga/quality_check.py --a <config A> --b <config B, the reference> --label <name>` does this check on 8 chat
prompts: it starts the two engines one after the other, finds the first different token of each answer, and tests
if it is a near-tie in both engines. It also gives the mean difference of the log probabilities before that token.
[EXP-0010](../research/EXP-0010-quality-gate.md) is its first use. `--a-set-arg=--name=value` (and `--a-drop-arg`,
`--a-env`, the same for B) change a copy of a run config. For example, the reference in EXP-0010 is llama.cpp with
`--b-set-arg=--cache-type-k=f16 --b-set-arg=--cache-type-v=f16 --b-set-arg=--ctx-size=8192`.

The gate compares greedy answers, so it stops at the first different token. For a change that can alter the
output, also use the yardstick. It compares the next-token probabilities at 5,000 positions of fixed texts:

```bat
.venv\Scripts\python.exe vaga\yardstick.py run --config <run config> --out <ref.tsv> --drop-arg=--draft --set-arg=--resident-budget-gib=14 --env STRATA_RESIDENT_PIN=0
.venv\Scripts\python.exe vaga\yardstick.py run --config <run config> --out <run.tsv> <the same options> --set-arg=--kv=int8
.venv\Scripts\python.exe vaga\yardstick.py compare <ref.tsv> <run.tsv> --segments
```

Each run takes about 5 minutes and writes a file of about 5 MB. Keep these files outside the repository.

Read a yardstick result (decision [D-014](DECISIONS.md)):

- **Top-1 agreement and KL** show how different a run is from the reference. They do not show which run is better.
- **Perplexity** shows how well a run predicts the real text. A higher perplexity is a loss of quality.
- A run with a KL above 0 and no perplexity loss is different, not worse. Do not reject a change for a KL above 0
  alone. Compare its numbers with the reference numbers below and with its speed gain.
- Look at each text, not only the total. The agent text has a high perplexity (about 37) and changes most.

Reference numbers ([EXP-0010](../research/EXP-0010-quality-gate.md) and [EXP-0012](../research/EXP-0012-precision-of-the-paths.md),
the reference is the yardstick setup with an fp16 KV cache):

| Comparison | Top-1 agreement | Mean KL | Perplexity (paired t) |
|---|---:|---:|---|
| int8 KV cache | 93.4% | 0.048 | +0.9%, not significant (t +1.3) |
| fp8 KV cache | 93.1% | 0.055 | −0.2%, not significant (t −0.2) |
| 11 to 16% of the expert work on the GPU | 93.5% | 0.055 | −2.5%, significant (t −3.3) |

`vaga/yardstick.py compare` gives the paired test: the change of the log loss per token with its 95% range and t.
With 5,000 tokens, a perplexity change smaller than about ±1.5% is within the noise ([EXP-0012](../research/EXP-0012-precision-of-the-paths.md)).

To check one difference by hand, find out if the first different token is a near-tie:

1. Start llama.cpp with the same model files on a free port.
2. Send the prompt and the common tokens to its `/completion` endpoint with `"n_probs": 5`.
3. Look at the top 5 tokens. If the two candidates have about the same probability, the difference is a near-tie.
   If the new build takes a token far down the list, look for a fault.

[EXP-0005](../research/EXP-0005-sync-0.2.27.md) shows this check.

## Hardware care

- Keep the runs few and short (decision [D-012](DECISIONS.md)). Three runs for each case are enough.
- The script stops the engine when free RAM falls below 1.5 GiB, and lets the GPU cool down between runs.

## Record

- Keep `research/data/bench.jsonl` in git. It holds no local paths.
- Write the result in an experiment file, with the hardware, the settings, the date and the free RAM.
