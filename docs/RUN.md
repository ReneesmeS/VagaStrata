# Run

This page tells you how to prepare Qwen4-35B-A3B and how to start the API server.

## 1. Get the model

Download the two GGUF files of Unsloth's Qwen4-35B-A3B in the quant that you want. We use UD-IQ4_XS:

- Shard 1 (`...-00001-of-00002.gguf`, 20.5 GB) is the model.
- Shard 2 (`...-00002-of-00002.gguf`, 11.5 GB) is the n-gram table. The engine reads only the rows that each
  token needs, directly from the SSD.

Compare the SHA-256 of each file with the value on Hugging Face.

## 2. Prepare the Python environment

1. Make a virtual environment in the repository folder: `uv venv .venv --python 3.12`.
2. Install the packages: `uv pip install --python .venv\Scripts\python.exe -r terminal\requirements.txt`.

## 3. Make the pack (one time)

Run these commands from the repository folder with the `.venv` Python. Replace `<shard 1>` and `<pack>` with your
paths. The pack can be next to the model.

1. Make the pack index (about 0.8 GB). The experts stay in the GGUF, and the merged tensors are read in place:

   ```bat
   python terminal\tools\iq_pack.py --gguf <shard 1> --out <pack> --skip-experts --compat-bf16
   ```

2. Make the pack of the DFlash2 drafter (0.22 GB, about 10 seconds). First download `model.safetensors` (0.79 GB) and
   `config.json` of [RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2):

   ```bat
   python terminal\tools\dflash2_pack.py <folder>\model.safetensors <folder>\config.json <pack>\dflash2-q4.pack --q4_0 --q4_0-selector
   ```

   Or use the draft layer of the model file. It needs no download and writes about 6% slower
   ([EXP-0030](../research/EXP-0030-dflash2.md)). Make it (about 0.3 GB):

   ```bat
   python terminal\tools\mtp_rt_q4.py --gguf <shard 1> --out <pack>\mtp-rt
   ```

   Then, in the run config below, write `"--mtp", "<pack>\\mtp-rt", "--spec", "3"` in place of the options from
   `--draft` to `--draft-conf`, and `"STRATA_MTP_KEEP": "1"` in place of `STRATA_DF2_HEAD`. Use a shard 1 with Qwen's
   draft layer of 2026-12-07: Unsloth's revision `9bf175881f72` or later. It writes about 8% faster than the older draft
   layer ([EXP-0020](../research/EXP-0020-draft-layer-1207.md)). To update an older shard 1 in place, read and then run
   Unsloth's `MTP/graft_mtp.py`: it downloads only the draft layer (0.59 GB) and checks the SHA-256 of the old and the
   new file.

3. Make an expert profile (uniform):

   ```bat
   python terminal\tools\make_profile.py --no-base --n-layer 40 --n-expert 256 --out <pack>\expert-profile.bin
   ```

## 4. Write a run config

The server reads a JSON run config. This example is for 8 GB of VRAM, 32 GB of RAM and 256K context:

```json
{
  "exe": "<repository>\\build\\vaga-q4_lite\\vagastrata.exe",
  "args": ["--pack", "<pack>", "--native", "<shard 1>", "--ple-gguf", "<shard 2>",
           "--expert-profile", "<pack>\\expert-profile.bin", "--expert-cache", "auto", "--prefill", "auto",
           "--max-context", "262144", "--kv", "int8", "--kv-resident", "20480",
           "--draft", "dflash2", "--draft-model", "<pack>\\dflash2-q4.pack", "--draft-fallback", "none",
           "--draft-tap", "block-input", "--spec", "8", "--draft-cap", "8", "--draft-conf", "0.7",
           "--lookup-max-t", "12", "--vram-physical",
           "--adapt-async", "1", "--adapt-swaps", "96", "--resident-experts", "--pool-affinity", "p-cores",
           "--vram-reserve-mib", "300", "--conversation-cache-mib", "0"],
  "env": {"STRATA_DF2_HEAD": "native", "STRATA_FILE_RELEASE": "1", "STRATA_ROW_PF": "4096"},
  "cwd": "<repository>\\terminal",
  "tokenizer": "<pack>\\tokenizer",
  "model_name": "qwen4-35b-a3b",
  "lib_dirs": ["<CUDA folder>\\bin\\x64"],
  "host": "127.0.0.1",
  "port": 8080
}
```

Why these options:

| Option | Reason |
|---|---|
| `--ple-gguf <shard 2>` | Without the n-gram table, every result changes. |
| `--resident-experts` | Keeps a RAM copy of most experts and leaves 5 GiB of RAM free after the copy at the start. The copy follows the use: the most used experts take the places of the least used ones ([EXP-0028](../research/EXP-0028-ram-copy-follows-the-use.md)). Its size follows the free RAM: it gives RAM back to other programs and takes it again later ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)). The default mode pins all experts, and Windows refuses that on a 32 GB machine. |
| `--conversation-cache-mib 0` | The default cache takes up to 8 GiB of RAM. Then Windows cannot page-lock the RAM copy. |
| `--pool-affinity p-cores` | The CPU experts run on the P-cores. E-cores in the pool make it slower on this laptop ([EXP-0021](../research/EXP-0021-cpu-expert-path-profile.md)). |
| `--adapt-async 1 --adapt-swaps 96` | The adaptive tier swaps experts into the expert cache between the verify windows, and no window waits for it: write +7.0 to +7.5% on the warm server at 256K, the same read speed ([EXP-0022](../research/EXP-0022-lossless-options.md), decision D-022). The asynchronous tier needs two exchange buffers for each swap: 96 swaps keep the page-locked memory of the blocking tier, so the server also starts when the RAM copy fills the shared GPU memory. The RAM copy gives RAM back only with `--adapt-async 1`. |
| `STRATA_ROW_PF=4096` | The CPU expert pool requests the weights 4 KiB ahead of the row that it computes. Without it, the rows wait for RAM latency: the pool's rows phase is 1.4 to 1.5 times faster with it, and the output bits do not change (EXP-0021, decision D-021). Since 2026-12-21 it is also the engine's default on this CPU type (D-024). |
| `--kv-resident 20480` | The whole KV cache goes to page-locked RAM, and 20,480 cells of each attention layer stay in VRAM. The freed VRAM holds about 1,540 more experts (about 1,860 since [EXP-0029](../research/EXP-0029-dense-blocks.md)): write +13.8%, read +33% at 4K and +68% at 24K ([EXP-0019](../research/EXP-0019-kv-in-ram.md)). The output does not change. |
| `STRATA_FILE_RELEASE=1` | The CPU pool reads the experts outside the RAM copy from the mapped model file. This switch moves those pages out of the engine's working set while an answer is written. Without it, free RAM can fall below 1.5 GiB, and the RAM copy does not give RAM back. |
| `--draft dflash2`, `--draft-tap block-input` | The DFlash2 drafter proposes a block of tokens, and the main model checks them. It does not change the quality ([EXP-0030](../research/EXP-0030-dflash2.md), decision D-026). The tap option fits this drafter's training. |
| `--draft-conf 0.7` | The lowest product of the drafter's probabilities for a token to go into a verify window. Each token in a window costs about 4 ms here, so a high value is better than upstream's 0.35. |
| `--vram-physical` | The expert cache uses the VRAM that the card has free, not only the part that Windows gives to one program: 2,472 instead of 2,001 experts. Write +5.4%, read +4.5%; with 18 GiB of free RAM at the start +10% and +16% ([EXP-0034](../research/EXP-0034-engine-round-0.2.44.md), decision D-030). Leave it out when the graphics card drives a display, or when a game or another program with a large need of VRAM runs beside the engine. |
| `--lookup-max-t 12` | Text that the model copies, for example an edited file, goes through windows of up to 12 tokens. Edits of files are about 5% faster (EXP-0034). |
| `STRATA_DF2_HEAD=native` | The drafter uses the output head of the model, not a small copy with a part of the vocabulary. |
| `STRATA_MTP_KEEP=1` (with the draft layer) | At 256K, the engine can remove the draft layer to free VRAM (with the whole KV cache in VRAM, it does). This switch keeps it. |

For 128K context, set `--max-context` to `131072`. The KV cache in RAM is then half as large. The RAM copy held 14.3
instead of 13.1 GiB of experts, and the VRAM 2,123 instead of 2,003 experts (2026-12-22, without `--vram-physical`). [V]

## 5. Start the server

1. Start with about 24 GB of free RAM for the full speed: the engine page-locks up to 16 GiB (the RAM copy, the KV cache
   and buffers). With less free RAM, the RAM copy is smaller and the engine writes more slowly. You can start other
   programs later: the engine gives RAM back to them ([EXP-0032](../research/EXP-0032-ram-copy-gives-back.md)).
2. Start the server from the `terminal` folder:

   ```bat
   ..\.venv\Scripts\python.exe -m serve.server --engine strata --config <run config> --port 8080
   ```

3. Wait for the engine to load (about 25 s).
4. Open `http://127.0.0.1:8080` for the chat page, or connect an app to the OpenAI or Anthropic API on that address.

## 6. Ask a question

The reasoning effort of Qwen4 is `off`, `low`, `high` (the default) or `xhigh`. Set it for each request:

```powershell
$b = @{ messages = @(@{ role = 'user'; content = 'Hi' }); chat_template_kwargs = @{ reasoning_effort = 'low' } } | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://127.0.0.1:8080/v1/chat/completions" -Method Post -ContentType 'application/json' -Body $b
```

The server also accepts the OpenAI words: `minimal` is `off`, `medium` is `high`, and `max` is `xhigh`.

To set the level for requests that do not name one, add the key `reasoning_effort` to the run config, for example
`"reasoning_effort": "xhigh"`. The values are `none`, `low`, `medium`, `high` and `xhigh`. The chat page always sends
its own level, and its highest one is `high`.

## 7. Pictures (optional)

The server reads pictures with `vagastrata-vision.exe` and the model's `mmproj` file
([EXP-0014](../research/EXP-0014-pictures.md)).

1. Build the reader: `vaga\build_vision.cmd`. The program is `build\vaga-vision\bin\vagastrata-vision.exe`.
2. Put `mmproj-F16.gguf` of the model's repository in the model folder. Record it in `research/models.md`.
3. Add a `vision` section to the run config. The server then gives the engine `--vision`:

   ```json
   "vision": {"exe": "<repo>\\build\\vaga-vision\\bin\\vagastrata-vision.exe", "mmproj": "<model folder>\\mmproj-F16.gguf",
              "model": "<model folder>\\<shard 1>.gguf", "gpu": false, "elastic": true, "elastic_idle_s": 60}
   ```

- `"gpu": false` reads pictures on the CPU (about 2 s each, about 1 GiB of RAM). The GPU reader needs 1.1 GiB of VRAM.
- `"elastic": true` starts the reader with the first picture and stops it after `elastic_idle_s` seconds without one.
  While it runs, the write speed is about 9% lower ([EXP-0018](../research/EXP-0018-pictures-run-config.md)). A shorter
  idle time shortens this time; each restart costs about 2.3 s on the next picture.
- A reader that cannot start does not stop the engine: the picture request fails with HTTP 503, and text works.

## Problems

| Problem | Cause and remedy |
|---|---|
| The engine stops with `pinned-memory-exhausted`. | Version 2026.12.2 avoids the usual cause, a double commit charge at the start ([EXP-0011](../research/EXP-0011-commit-double-charge.md)). If it still happens, the Windows commit limit is full: close programs and start again. |
| The write speed is lower than usual. | Less free RAM at start means a smaller RAM copy. Close programs and start again. |
| The write speed falls while another program runs. | That program needs RAM, and the RAM copy gave a part back: the engine log says `the RAM copy gives RAM back`. It takes the RAM again when 6 GiB or more are free. |
| The draft layer (`--mtp`) is not loaded at 256K. | Set `STRATA_MTP_KEEP=1` in the run config's `env`. |

More limits are in [LIMITATIONS.md](LIMITATIONS.md).
