# Changelog

This file lists the changes of each version.
The format is [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). A version name is `YEAR.MONTH.N`.
Each version names its upstream base and the upstream commits that it ports (decision D-018).

## [Unreleased]

## [2026.12.9] - 2026-12-28

Upstream base: v0.2.27 (117c554a8) with the ports of the earlier versions. New ports in the engine: `e08288313`,
`1080bd06f`, `5eedc4a7a` (in part), `1a8001cf7`, `7904b010e`, `2e2190a2e`, `162e5e90c`, `d6712de45`, and the pull
requests #10371 and #7999. New ports in the server and the picture reader: `046799b28` (in part), `765a276b2`,
`71ccbcd01`, `497e8ae9c`, `8f301fa62`, `b8aeaff3d`, `50c9dc11c`, `2ab986f25`, `dac61886c`, `c1fb2a037`, `3da252681`,
`f9fe657af`, parts of v0.2.37, and the pull requests #11177, #10915, #12025, #11850 and #12050.

This version has no installer and no launcher: you write the run config by hand (docs/RUN.md). The server reads the tool
calls of Qwen4 by its control tokens: 44 of 44 recorded replies with a call are right; before, 34 were. A follow-up
request repeats the tokens that the model wrote, so the engine reads the last reply again less often (in 2 of 136 cases;
before, in 68). With 18 GiB of free RAM at the start, the two new options of the run config write 10% and read 16%
faster (EXP-0034). Build both programs again: `vaga\build.cmd` and `vaga\build_vision.cmd`.

### Added

- `vaga/upstream_digest.py` lists upstream changes of the Control files that the server uses. It leaves out commits that
  change only files that we removed.
- A test that the server reaches only 21 files of upstream's Control code (`terminal/serve/test_server_reach.py`,
  decision D-027). A port of an upstream commit could bring back an import of the installer.
- `--vram-physical` (Windows, off by default) sizes the expert cache from the free memory of the graphics card itself,
  not from the budget that Windows gives to the process. On the test laptop the difference is about 760 MiB. Use it only
  when the card drives no display (upstream #10371, salihyesil59). It wrote 5.4% and read
  4.5% faster (EXP-0034).
- `--lookup-max-t 12` or `16` works with the DFlash2 drafter: a copy window can be longer than the 8 rows of the drafter
  (upstream #7999, RubenTorney). It is off by default: without the option, a copy window has at most 8 tokens with
  DFlash2, as before. With 12, edits of files are
  about 5% faster (EXP-0034). `--draft-cap` limits only the windows of the drafter now, not the copy windows.
- `notices/BASALT-MIT.txt`: the license notice of Basalt. The shorter decode of the IQ4_XS rows (below) comes from it.

### Changed

- The run config of docs/RUN.md has `--vram-physical` and `--lookup-max-t 12` (decision D-030).
- The settings register (`terminal/data/settings-register.json`) names the engine switches that our server sets. Before,
  it named those of upstream's installer.
- The server makes the record of `GET /v1/telemetry` itself (`terminal/serve/telemetry_snapshot.py`). Before, it called
  a function of the launcher. The record is the same.
- The server finds the folder of the draft cost tables itself (run config key `"draft_costs": true`). The folder is
  the same.
- The drafter's options in the run config are used as they are written (`terminal/serve/drafter.py`). Before, the
  server went through upstream's automatic choice of a drafter (`strata_control/drafting.py`), which looks at the
  graphics card and at the drafters of the installer. The run config of docs/RUN.md starts with the same options as
  before. `"drafting": "off"` still starts without the drafter.
- When a start with DFlash2 ends before the engine is ready, the server starts once more without a drafter, as before.
  The message now says so. Before, it said that the draft layer starts. `/metrics` gives the reason in
  `drafting_note`, also after the server unloaded the engine and loaded it again.
- A run config can set `"reasoning_effort": "xhigh"`, the highest thinking level of Qwen4. Before, the server refused
  it, because it knew the model only by the name of upstream's engine program.
- The price of a window size that only text copies use is measured again after 16 rounds, not after 300. The first
  rounds of a size are its slowest, and they kept it out for half of a long file (upstream #11211, router0mail). With
  DFlash2 it needs `--lookup-max-t`.
- The messages of the engine name the tools and options of this fork. Some named upstream's setup or a tool that is
  removed.
- A verify window waits only for the n-gram rows of its own tokens. Before, the server asked for the rows of all seven
  drafts of DFlash2 and waited for all of them, also when `--draft-conf` let only two into the window. The rows of the
  last token are asked for before the drafter runs. The output does not change.
- The CPU rows of IQ4_XS experts decode the weights with fewer steps when an expert has two or more tokens: 1 to 5% less
  time for these rows on one P-core, with the same output bits (Basalt #2526, larryllr).
- The code of a prompt kernel for Volta GPUs is compiled only for these GPUs (upstream `162e5e90c`). It never ran on
  another GPU.
- The documents have the state of this version. The README has the speeds of the run config with its two new options.
  docs/BENCHMARK.md tells how two setups write the same words. docs/RUN.md names the run config key `reasoning_effort`.

### Removed

- Upstream's installer (`terminal/setup.py`), its launcher (`terminal/strata_cli`, `terminal/bin`, the `strata`
  commands) and the Control code that the server does not use, with their tests. 21 files of `terminal/strata_control`
  stay. This fork starts the server with a run config (docs/RUN.md).
- The tools that nothing here needs: upstream's benchmark and MCP server, the downloads, the tokenizers of removed
  models, the packer of NVFP4 files and the converters of `.strata` files. Also the tools for upstream's own pack format
  (`strata_pack.py`, `pack_index.py`, `pack_layer.py`) and `mtp_rt.py`. This fork makes its files with `iq_pack.py` and
  `mtp_rt_q4.py` (docs/RUN.md).
- The Python packages that only the installer used: `pyyaml`, `tqdm`, `requests`, `zstandard` and what they need, and
  `textual`.
- llama.cpp's Python package for GGUF files (`engine/third_party/strata-gguf-py`). Only removed tools used it. The tests
  of our own GGUF reader and writer compare them with recorded checksums of its results. These cover the type table and
  whole files too now. `STRATA_GGUF_PY=<folder>` runs the direct comparison.
- The step `snapshot` of `tools/check`. It recorded what the launcher would start.
- The data of the installer: expert profiles for other models, lists of downloads, and the prompts of upstream's
  benchmark. `make_profile.py` has no base profile without `--base`, and it needs `--out`.
- The advice to run the setup, the launcher or the app in the messages of the server. They name the run config now.
  The texts of picture generation still name the setup.
- The run config keys `dflash2`, `draft_model`, `draft_tap` and `draft_vocab`, and the values `auto`, `mtp` and
  `dflash2` of `drafting`. They were for the automatic choice of a drafter. The server says at the start that it does
  not use them. Write the drafter's options in `args` (docs/RUN.md). Before, `"drafting": "dflash2"` also turned off
  the second start without a drafter.
- The server does not take the lock of upstream's updater and calibration tool any more (`strata_control/runtime.py`).
  This fork does not use these two programs.
- Saved tunings: the server does not look for the saved settings of upstream's tuner any more
  (`strata_control/presets.py`). The run config is used as it is written.
- The server does not work out the size of the conversation cache from the RAM any more
  (`strata_control/conversation_cache_size.py`). It did so only on a computer with more than 32 GB. Without
  `--conversation-cache-mib`, the engine uses its own default (at most 8 GiB).
- The hipBLASLt tuning tables for AMD cards (`strata_control/hipblaslt_tuning.py`) in the server.
- The start options for upstream's own Qwen4 files and its engine program `strata-q4-lite`
  (`terminal/serve/qwen4_kind.py` with `strata_control/qwen4_family.py`). Their run config keys are `qwen4_mtp`,
  `qwen4_mtp_mode`, `qwen4_mtp_spec`, `qwen4_loop`, `effort` and `thinking`. The run config of docs/RUN.md never used
  them.
- The server code for the models Ling 3.2, Hy4-Flash and Inkling 2: `ling32_kind.py`, `hy4_kind.py`, `inkling_kind.py`,
  their dialects, their output parsers and their tests. Their parts of other files are gone too: the pictures of
  Hy4-Flash, the raw `/completion` route, their settings, the `disk_*` fields of `conversation_cache` in `/metrics`, and
  the hidden level "Max" of the web page. This fork does not have their engines (decision D-002). To bring one back, see
  docs/NEW_MODEL.md.
- The names of upstream's program packages in a run config (`"exe": "component:..."`,
  `strata_control/engine_component.py`), for the engine and for the picture reader. Write the paths of the programs, as
  in docs/RUN.md. The server refuses the other form at the start and says what to write.
- The server does not look for another picture reader any more. Before, it took the reader beside the engine when the
  one in the run config was missing or came from an older engine package.
- The warning for a Qwen3.6 start whose context does not fit the graphics card (`strata_control/own_path_fit.py`). This
  fork does not have the engine of Qwen3.6 (decision D-002).
- The launcher options of Ling 3.2 and of upstream's own Qwen4 files in the settings register (48 entries,
  `terminal/data/settings-register.json`).

### Fixed

- Tests that failed on Windows each time or now and then. They did not wait for the end of a second process or of a
  thread: `test_server_script_mode.py`, `test_exit_with_parent.py`, `test_vision_cpu_fallback.py`,
  `test_vision_ready_pipe.py`, and `AmdTelemetry` in `test_server.py`.
- `tools/check`: a test file that cannot be loaded counts as one failure, and the other files of the step run. Before,
  one such file stopped the whole step.
- A number in `args` of the run config (`"--spec", 8`) reaches the engine as text. Before, a start with DFlash2 and a
  number in the list ended with a `TypeError`.
- `"effort_position": "end"` has no effect for Qwen4, and one line says so. The template of Qwen4 writes the thinking
  level at the top of the prompt. Before, the server said that it writes the level at the end, and a `strata_prefix`
  covered too few tokens.
- With Qwen4, a reply that ends in a tool call that cannot run is written again one time. The name of the tool is
  unknown, the call breaks off inside the name, or the parser cannot read it. Before, only the older Qwen models had
  this second try, and the client got the text of the call (upstream v0.2.37). `STRATA_TOOL_MARKUP_RETRY=0` turns it
  off.
- A tool call that comes back in the history is rendered as the model wrote it: the spelling of each value (`True`,
  `1.50`) and the order of the arguments. Before, a small difference made the engine read the whole last reply again
  (upstream #9857, celvin; EXP-0033). `STRATA_TOOL_ARGS_AS_WRITTEN=0` turns
  it off.
- An answer that a client sends back without its thinking gets the thinking that the server wrote for it. The template
  of Qwen4 keeps the thinking of earlier turns, so without it the engine read the whole last reply again (upstream
  #10018, kelvincht). The server finds it by the whole conversation before it, so two equal answers do not mix (upstream
  #11314). When the prompt fills 85% of the context, the thinking is left out, and the prompt is the one that the client
  sent. The token count of the Anthropic API counts it too. `STRATA_RESTORE_REASONING=0` turns it off.
- With Qwen4, the server closes the thinking as the template writes it, without line breaks around `</think>`: when a
  thinking budget is spent, before a forced tool call, and with `reasoning_close_retry`. Before, the next turn read the
  whole reply again (upstream #8562, macek-systemart).
- An answer that starts with a code block right after `</think>` is an answer, also when a quote or a backtick stands
  before the tag. Before, the whole answer could stay in the thinking, and the reply was empty (upstream `046799b28`).
  When a request has tools, this holds only behind inline code that is closed: a tool call that the thinking only quotes
  must not run.
- A tool argument that holds XML `<parameter ...>` elements stays whole. Before, the value ended at the first
  `</parameter>`, and the client got a cut file as a complete one (upstream #11220, Szilagyi-Sandor-Matyas). The parser
  looks for each tag of a long value one time: an argument of 20 KB that quotes tool calls takes 0.3 s of CPU, not 1.1
  s.
- With Qwen4, a tool call ends at the model's own control token. A file that quotes tool calls or tags reaches the
  client whole, and a call that a file only quotes does not run. Before, the server guessed from the text: of 44 real
  replies with a call, it read 10 wrong. Six files arrived cut, two calls had no end, and one page ran three calls that
  it only quotes (EXP-0033). `STRATA_CALL_TAGS=0` turns it off.
- With Qwen4, a tag that a reply quotes stays text in the next prompt. Before, it became a control token there: the
  model saw a tool call that it had not made, and the engine read the whole reply again.
- A tool call right behind a code block: the tag `<tool_call>` is no text of the answer any more. The template of Qwen4
  writes nothing between an answer and its call. When the answer ended with a code block, the client saw the tag, the
  next prompt had it twice, and the engine read the whole reply again. The call itself ran before too.
- A tool name with an invisible character in it (a zero-width space) finds its tool, if only one tool matches (upstream
  #10785 and #10919, Burntgogi).
- The JSON and stream answers name their character set (UTF-8). Windows PowerShell 5.1 showed other characters than
  ASCII wrongly (upstream `8f301fa62`).
- A picture in a tool result that the server has read before does not start the picture reader again. Before, each later
  turn of such a conversation started it: about 1 GiB of RAM and a 9% slower write speed for a minute. A picture that
  the server cannot open does not start it either, for example a broken `data:` address (upstream #10715,
  theCosmicCrafter). A damaged PNG or JPEG file still does: only the reader finds that out.
- A reply that stops inside the arguments of a tool call goes on from the same place. The server forbids the end token
  for one token, at most four times in a reply. Before, the client got a call without an end. The second try (above)
  cannot help there, because the client knows the call already. `STRATA_TOOL_MARKUP_RETRY=0` turns it off.
- The web page: a message with a picture that the server cannot read goes back to the message box, with a button that
  removes the picture (upstream #8447, MarrasFederico). The monitor shows no write speed from a request of one token
  (upstream #8545, rudycelekli).
- A JSON answer (`response_format`) that holds a code block inside a text value is accepted. Before, the server cut it
  at the code block and answered with an error. A schema can refer to one alternative of a list (`#/$defs/x/oneOf/0`).
  Both from upstream.
- The server can stop a picture reader that has already ended (upstream).
- A prompt that repeats a reply repeats the tokens that the model wrote. Before, the engine read the whole last reply
  again in two cases. The model can split a text otherwise than the tokenizer does. Or it writes a line break beside a
  tag (before `</think>` or `<tool_call>`), and the template removes it. The server keeps the tokens of the last eight
  conversations (`terminal/serve/held_tokens.py`). A quoted tag never becomes a control token, and the text of the
  system, the user and the tools never changes. Upstream has open reports of the first case (#11149, #8166).
  `STRATA_REPLY_TOKENS=0` turns it off.
- `NaN`, `Infinity` and `1e999` in the arguments of a tool call stay text. Before, the client got arguments that are not
  valid JSON (upstream #11177, Szilagyi-Sandor-Matyas).
- Each streamed event goes out at once (`TCP_NODELAY`, upstream #10915, VitalyAnkh).
- The token count of the Anthropic API leaves out the tools when `tool_choice` is `none`, as the request itself does
  (upstream #12025, matias-casal).
- When another program holds the log file, the server writes its log to a file beside it. Before, it did not start
  (upstream report #12079).
- After a STOP (the client left, or a stop text was found), the engine puts the state of the session back to the last
  token that the client got. Before, the n-gram history and the tails of the attention index stayed one window ahead, so
  the next message continued from a wrong state (upstream #8765, nentor). A STOP that comes right after a request is not
  lost any more (upstream #8275), and a cache entry that is gone does not end the engine (upstream #7699, giphoo).
- The KV stream does not write past its list when one window needs more KV blocks than there are slots (upstream
  #10738). The run config of docs/RUN.md does not reach this case.
- When the graphics card is gone (a driver reset, or Windows took it away), the engine ends at once, and the server
  starts it again. Before, it could hang (upstream #10775).
- The picture reader prepares a picture as Qwen does. It resizes the picture directly to the size that Qwen's rule
  gives. Before, it added black bars, and it rounded another way when a side was exactly between two sizes (upstream
  #12050, i-Vladimir-i). Transparent parts become white. Before, they got the color that is stored under them, mostly
  black (upstream #11850, router0mail). Build the reader again: `vaga\build_vision.cmd`.
- CUDA 12.9 and 13.0 make wrong code for two byte stores of a Q8_0 scale. The two kernels use another form now (upstream
  `d6712de45`, zacharyblasczyk). The run config of docs/RUN.md does not run them.

## [2026.12.8] - 2026-12-22

Upstream base: v0.2.27 (117c554a8) with the nine ports of 2026.12.4. New ports: the DFlash2 drafter (`61c21fece`), five
parts of the CPU pool of v0.2.37 (`642d27b6a`), the zero-copy reads of #8076, the AVX2 scales of #8693, and two fixes of
the server's output parser (`a16119dac`, `6a134bcc2`). With 20.5 GiB of free RAM at the start and 256K context, the
server writes 80.3 and reads 2,165 tok/s; the build of 2026-12-21 wrote 64.9 and read 833 tok/s on the same words
(EXP-0030). The engine needs fewer reads from the SSD, and on Windows it gives RAM back when other programs need it.

### Added

- The DFlash2 drafter for Qwen4 (`--draft dflash2`): a port of upstream `61c21fece` by ferstar, with work of Noir-Lime
  and li-yifei (#7797, #7810, #7949). It proposes a block of tokens in one pass, from the states of the main model. Its
  file is a separate download of 0.79 GB; `terminal/tools/dflash2_pack.py` makes a pack of 0.22 GB from it. It does not
  change the quality: a draft counts only if it is the token that the main model picks, and the main model's
  probabilities differ no more than between two starts of one setup (EXP-0030). Without `--draft dflash2`, the engine
  runs as before. Two tests come with it: `dflash2_attention_mode_test` (CPU) and `dflash2_q4lite_test` (GPU).
- `vaga/test_cpu.cmd`: builds and runs the CPU tests of the engine (197 tests, about 3 minutes, no GPU and no download;
  decision D-023). They compare the CPU kernels with ggml bit for bit. `engine/third_party/strata-ggml` stays as their
  reference; the engine program does not contain it. On 2026-12-22, 187 tests passed, 10 were skipped and none failed.
- A CPU test of the rules of the RAM copy (`ram_copy_rules_test`), and GPU tests of its moves and its pieces (in
  `file_expert_source_test`).
- `vaga/bench_warm.py --mixed`: each request has a text of another kind (prose, C++, docs, Python, JSON, CUDA). One text
  again and again hides the work of the caches. `--free-start-gib <N>`: the script holds RAM, so that a session starts
  with N GiB of free RAM.
- `vaga/bench.py` and `vaga/bench_warm.py` look for other programs: a run waits until the CPU and the GPU are free, and
  the record has the CPU use and the RAM growth of other programs. A run beside other work gets the status `disturbed`;
  the script repeats it, and the comparison leaves it out (docs/BENCHMARK.md, AGENTS.md rule 8).
- Eleven experiments in `research/`: options without a loss of quality (EXP-0022), the file pages of a prompt
  (EXP-0023), the look-ahead and the read-ahead of the decode (EXP-0024, EXP-0025), a more precise draft layer
  (EXP-0026: no gain), three changes with the same output bits (EXP-0027), the RAM copy that follows the use (EXP-0028),
  the dense matrices in blocks (EXP-0029), the speed and the quality of DFlash2 (EXP-0030), upstream 0.2.37 against our
  engine (EXP-0031: the same speed within the noise), and the RAM copy that gives RAM back (EXP-0032).
- The reviews of upstream v0.2.30 to v0.2.37 and of other engines (`research/upstream.md`), and three scans of papers
  (`research/papers.md`).

### Changed

- The run config of docs/RUN.md uses the DFlash2 drafter (decision D-026) and the asynchronous adaptive tier
  (`--adapt-async 1 --adapt-swaps 96`, decision D-022). This tier swaps experts into the expert cache between the verify
  windows: write +7.0 to +7.5% on the warm server at 256K, the same read speed (EXP-0022). The speed table of the README
  is measured with this run config (EXP-0032).
- The engine on Windows with `--resident-experts`: the size of the RAM copy follows the free RAM. When other programs
  leave less than 3.5 GiB free, the engine gives pieces of 1 GiB back at once, also while the server waits for a
  request. When 6 GiB or more are free, it takes a piece again. The start leaves 5 GiB free (before: 4.25 GiB). With 17
  GiB locked, Windows writes other programs' memory to the page file below about 3 GiB of free RAM; with this change it
  wrote nothing while another program took 5 to 6 GiB. It needs `--adapt-async 1` and `STRATA_FILE_RELEASE=1`
  (EXP-0032).
- The engine with `--resident-experts`: the RAM copy follows the use. Before a prompt borrows expert slots, their
  experts move from the card to the RAM copy, to the places of the least used ones. While an answer is written, one
  background thread reads the most used experts that only the model file has into places of the least used ones. Before,
  the start filled the RAM copy by the expert profile, and only an exchange with the expert cache changed it. The output
  can change, as it does with another amount of free RAM: other experts run on the GPU (decision D-014, EXP-0028).
  One-shot runs read 47% faster. On the warm server with 20.5 GiB of free RAM at the start, a verify window reads about
  16 instead of 68 experts from the model file. This replaces the older opt-in policy with its seven switches
  (`STRATA_RAM_ADAPT`, `STRATA_RAM_ADAPT2`, `STRATA_RAM_ADAPT_CACHED_W`, `_PER_LAYER`, `_PROMPT_W`, `_QUEUE` and
  `_SKIP_TOP`).
- The engine places the dense matrices in blocks of 32 MiB of VRAM. Before, each matrix had an allocation of its own,
  and the driver rounds each allocation up to 2 MiB: 550 MiB were lost, now 34 MiB. The expert cache at 256K holds 1,933
  instead of 1,608 experts. The idea is that of upstream #9395 (Zachary Blasczyk); the code is our own and 38 lines
  shorter than before (EXP-0029).
- DFlash2 takes about 200 MiB less VRAM than upstream's version, so the expert cache holds about 120 more experts: the
  selector's two tables stay in page-locked RAM (a draft reads 17 KB of them), all key and value rings are one
  allocation, and the states of a prompt lie in the VRAM that the prompt borrows from the expert cache (EXP-0030).
- The CPU expert pool: five parts of upstream v0.2.37 (`642d27b6a`, Niko1221 and contributors) with the same output
  bits. The hidden rows of an expert are quantized by the thread that ends its last gate/up task; the tasks begin on a
  multiple of 4 rows; the 4-row loops request their weights ahead; the activation quantizer and the shared IQ rows for
  two tokens have shorter dependency chains. The pool needs 9% less time and a window 3% (EXP-0031).
- The engine on Windows, with the GGUF in place: the CPU pool reads the experts outside the RAM copy directly from the
  mapped model file (`STRATA_COLD_OVERLAP` 4, as on Linux). One `PrefetchVirtualMemory` call asks for the pages of a
  layer's experts. Before, the host copied each of them into a stage buffer before the pool call. This is a port of
  upstream #8076 (chant170214). The output does not change. Together with the next two changes and about 20 GiB of free
  RAM at the start, one-shot runs write 11% faster (five pairs, 95% range +1.3 to +21.5%). On the warm server, +2.9% is
  within the noise (EXP-0027). `STRATA_COLD_OVERLAP=0` gives the copy path again.
- The AVX2 dots of Q4_K, Q5_K and IQ4_XS broadcast their scales from a register: the `dot_avx2.cpp` part of upstream
  #8693 (arnavprabhu). The same bits; the gate and up rows of the CPU pool are 4% faster (EXP-0027).
- The row prefetch of the CPU pool is 4096 bytes by default on x86 CPUs with AVX2 and without AVX-512 (decisions D-021
  and D-024). Before, `STRATA_ROW_PF` unset meant 0.
- The engine on Windows, with `--resident-experts` and the GGUF in place: the decode reads ahead. The router look-ahead
  queues its predicted experts, and 8 I/O threads read them into the stage buffers, so that the layer finds them staged.
  Before, the look-ahead only warmed pages and waited for each request. The output does not change. With 20.5 GiB of
  free RAM at the start: write +9.0% (95% range +5.8 to +12.2%); with about 23 GiB: within the noise (EXP-0025).
  `STRATA_IO_PREFETCH=0` turns it off. The look-ahead and the I/O threads run on the E-cores without power throttling.
- The engine gives back the pages of the model file that the CPU pool read directly (with `STRATA_FILE_RELEASE=1`, as in
  the run config of docs/RUN.md). They stayed in the working set, where Windows does not count them as free RAM
  (EXP-0028).
- The server starts a Qwen4 run config that names the DFlash2 drafter and its file (`--draft dflash2 --draft-model
  <file>`) as it is written. Before, it took the drafter out of the run config, because it looked only for a downloaded
  drafter of upstream's installer.
- `tools/check` runs only the steps that this tree has, and shows how much the drives wrote during each step. The
  settings register (`terminal/data/settings-register.json`) is made again from the engine code: 963 entries instead of
  1,792.
- docs/BENCHMARK.md: `--drop-arg=--draft` switches the drafter off. docs/LIMITATIONS.md and docs/ROADMAP.md: the state
  of 2026-12-22.

### Removed

- Python tools and scripts that nothing imports, runs or names, with their tests (165 files, 21,412 lines). They are the
  hand-run tests of batch slots, the conversation cache, conversation parking, split serving and the packaged Monitor;
  the scripts for parallel serving (`terminal/tools/par`); the trellis formats (`terminal/tools/trellis`,
  `terminal/ref/tqp`); `tools/squant`; the Qwen3.6 scripts of `terminal/tools/qwen35` (its test pictures stay); checks
  of sm_60 GPUs; and packers for other files. A tool stays if our code or documents use it, if it makes a file that we
  compile or import, or if it serves the tests of our kernels, new models, the expert profile or the cache policy.
- The split engine (`engine/src/split`, an opt-in program for 2 to 4 cards on Linux that the build never compiled) and
  its third-party code (`engine/third_party/sfnx`): 93 files, 27,720 lines, with their CMake option, a CPU test block
  and the tests that read these sources. The build compiles the same objects.
- Code that the build does not compile and that nothing includes, imports or runs (94 files, 34,252 lines): the
  multi-GPU layer (`engine/src/mgpu`, not linked into the program); the MPI tensor-parallel project (`engine/src/tp`);
  the MLA attention kernels, a HIP verify kernel, the Loop adapter stub and the Hy4 n-gram reader; the reader of
  upstream's `.strata` files with its zstd decoder (`engine/third_party/zstd-dec`); and `terminal/integrations`. The
  build compiles the same objects.

### Fixed

- The engine, with `--resident-experts`: a prompt kept the pages that it copied from the mapped model file in its
  working set until it ended (4 to 6 GB). With 20.5 GiB of free RAM at the start, free RAM fell below 1.5 GiB. Each copy
  out of the model file is now a `ReadFile` call, and no page of the mapped file enters the working set for it
  (EXP-0023, EXP-0028).
- The engine, with `--resident-experts` on Windows: the router look-ahead (`RouterLookahead`) never started, because the
  engine decided it while the startup's unbuffered handles were open (`FileExpertSource::warms()` was false). Now it
  starts. The output does not change. With 20.5 GiB of free RAM at the start: write +9.4% (95% range −3.9 to +21.1%,
  EXP-0024).
- The server's output parser: ports of upstream `a16119dac` and `6a134bcc2` (#10174). A code fence right after
  `</think>` ends the thinking. A tool call that the model writes right behind prose at the end of its reasoning is a
  tool call; before, the answer came back empty. A call right after a closed quote and `</think>` is a tool call too
  (#10195). Two rules are stricter than upstream's, because upstream's rules run a call that the text only quotes: the
  quote before `</think>` must be a closing one, and a call behind prose counts only when no answer follows.
  `terminal/serve/test_parser_quoted_calls.py` holds them. The fix for calls without `</parameter>` closers
  (`18c528b4f`, #10203) is not ported: it is for Hy4-Flash, and it runs calls that a file quotes.
- The Python tests on Windows wrote about 70 GB to the SSD in each full run. Four test files made files with the length
  of a model through `truncate()`, and Python on Windows writes every zero then: 48.5 GB in `test_progress_words.py`,
  20.6 GB in `test_strata_mcp.py`, and 1 GB each in `test_setup_ownfiles.py` and `test_net_plan_truth.py`. They now use
  sparse files (`terminal/tests/sparse.py`) and write 0.02 GB.
- The GPU tests of the dense matrices (`native_dense_price_test`, `native_dense_ple_key_test` and
  `native_dense_hc_default_test`) run again on the `q4_lite` build: their test file had the 48 layers of another model.

## [2026.12.7] - 2026-12-13

Upstream base: v0.2.27 (117c554a8) with the nine ports of 2026.12.4; the engine code is that of 2026.12.6. The run
config of docs/RUN.md requests the CPU expert rows 4 KiB ahead (`STRATA_ROW_PF=4096`, decision D-021). EXP-0021
profiles the CPU expert path: the rows wait for RAM latency, and the expert arena with a pin cap writes 18.1% faster
and reads 30.2% faster on the warm server at 256K when about 24 GiB of RAM is free at the start.

### Added

- research/EXP-0021: a profile of the CPU expert path on the setup of EXP-0019, and a test of settings. The rows of the
  CPU experts wait for RAM latency: with `STRATA_ROW_PF=4096`, the rows phase reads 40 to 47 instead of 27 to 32 GB/s,
  with the same output bits. The CPU pool and the PCIe stream are two parallel paths for the missed experts: the row
  prefetch with no PCIe share (`--pcie-frac 0`) gives 34.7 to 34.9 instead of 36.0 to 36.9 ms for each verify window.
  E-cores make the pool slower. Before each pool call the host works alone for 2.6 to 3.3 ms of each window, and for
  6.6 ms when the experts outside the RAM copy are read directly from the SSD. The expert arena with a pin cap
  (`STRATA_ARENA_PIN_GIB=12`, `STRATA_PIN_BY_NEED=1`, no `--resident-experts`) holds all experts in RAM: on the warm
  server at 256K it writes 18.1% faster and reads 30.2% faster than the RAM copy mode, with the same draft acceptance
  and a little more free RAM. research/EXP-0002: the arena with a pin cap works.

### Changed

- The run config of docs/RUN.md sets `STRATA_ROW_PF=4096` (decision D-021): the CPU expert pool requests the weights
  4 KiB ahead, and its rows phase is 1.4 to 1.5 times faster with the same output bits. On a warm server with the
  PCIe share of the start: write +1.4%, read +0.7% (within the noise; EXP-0021).
- research/EXP-0006: corrected. The GPU computes its cache hits while the CPU pool runs (the "R4 overlap" counter
  belongs to a path that a native pack does not use), and the pool's low read rate came from RAM latency.
- research/upstream.md: the review after v0.2.29 (reviewed up to `3c18849d1`: 21 Intel Arc, SYCL and packaging
  commits, all rejected); six pull requests of the watch list closed upstream for housekeeping; the benchmarks #8953
  (our GPU with upstream 0.1.77), #8981 and #8805; Basalt in the list of other engines.
- research/papers.md: the scan of the CPU expert path of 2026-12-09, with each source read again (the AVX-VNNI tier of
  Strata #7199, Basalt #955 and 0.7.2, the activation outliers, the split of the missed experts between the CPU and
  the GPU). The E-core result of Strata #8981 does not apply on this laptop.
- docs/ROADMAP.md: Now item 1 lists the measured next steps of the CPU expert path in order: the row prefetch, the
  expert arena, the precision, then the kernel ports. The arena needs about 24 GiB of free RAM at the start, so the run
  config of docs/RUN.md keeps the RAM copy mode; "More experts in the RAM copy" looks for a mode for less free RAM.
  The DFlash2 port is smaller than written before: upstream `61c21fece` applies to our tree except one removed file.
- docs/LIMITATIONS.md: the read mode of the experts outside the RAM copy and its dependence on the free RAM at the
  start; the RAM latency of the CPU expert rows; E-cores in the pool.
- `vaga/bench.py`, `vaga/bench_warm.py`, `vaga/repeat_check.py` and `vaga/quality_check.py` write placeholders for
  local names into a result line: the run config as `<run config 256K>` (with its context size) instead of its file
  name, and the pack folder as `<pack>`. The rows of `research/data` use the same placeholders, and the labels of
  their base setups end in `base`. The docs and the experiment records use the term "run config" of docs/RUN.md;
  research/EXP-0018 is now `EXP-0018-pictures-run-config.md`. AGENTS.md rule 3 and docs/STYLE.md: no names of local
  files.

## [2026.12.6] - 2026-12-08

Upstream base: v0.2.27 (117c554a8) with the nine ports of 2026.12.4; the engine code is that of 2026.12.5, and the
Release program stores only the file name of its PDB. The run config of docs/RUN.md keeps the KV cache in page-locked
RAM and uses Qwen's draft layer of 2026-12-07: write 61.7 against 51.1 tok/s and read 1,545 against 1,151 tok/s with
a 4,139-token prompt (EXP-0019, EXP-0020).

### Added

- research/EXP-0019: the KV cache in page-locked RAM at 256K (`--kv-resident 20480`). The expert cache grows from 67 to
  about 1,610 slots, and its hit rate from 7 to 14% to 60 to 75%. With `STRATA_FILE_RELEASE=1`, the server writes
  13.8% faster and reads 32.7% faster (4K prompts), and reads 68% faster at 24K. KV streaming does not change the
  output. The server keeps 2.9 GiB less RAM free during a request. A larger RAM headroom
  (`STRATA_RESIDENT_HEADROOM_GIB=7`) does not keep more RAM free and costs the write gain.
- research/EXP-0020: Qwen's draft layer of 2026-12-07. Shard 1 has the new draft layer (Unsloth's
  `MTP/graft_mtp.py`, 0.59 GB patched in place with SHA-256 checks; research/models.md), and `<pack>/mtp-rt-1207` is
  its runtime. With `--spec 3`, it writes 8.2% faster than the old draft layer with `--spec 2` (95% range −2.2 to
  +18.7%).
- research/upstream.md: the review of upstream v0.2.29 (reviewed up to `3f72fa282`), the watch list and the other
  engines (llama.cpp, ik_llama.cpp, PolyStrata, RustingStrata, two Strata forks for 8 GB laptops).
  research/papers.md: the scan of 2026-12-08, with a new section for the CPU expert kernels.

### Changed

- docs/RUN.md: the example run config keeps the KV cache in RAM (`--kv-resident 20480`, `STRATA_FILE_RELEASE=1`), with
  the cost in free RAM, and uses the draft layer of 2026-12-07 with `--spec 3` (how to update an older shard 1).
  README.md: the speed of this setup (write 61.7, read 1,545 tok/s with a 4K prompt; read 2,011 tok/s at 24K).
  docs/LIMITATIONS.md: the expert cache, the draft layer, the RAM copy and the free RAM with the KV cache in RAM.
  docs/DECISIONS.md: D-020, the run config keeps the KV cache in page-locked RAM.
- docs/ROADMAP.md: the CPU expert pool already splits the rows of each expert into tasks (`run_split`); the old
  hypothesis "one whole expert is one job" was wrong. Now item 1 names the changes with the same output bits from
  upstream #8693, llama.cpp #33343 and #23309, and ik_llama.cpp #3095. Next: the free RAM with the KV cache in RAM,
  `--expert-cache-per-layer`, the ports from v0.2.29, and llama.cpp b13085 or later as the new reference. Later:
  the GSQ-RCO files and the DFlash2 drafter.
- `vaga/bench_warm.py` waits for 24 GiB of free RAM before a session (was 21 GiB): with the KV cache in RAM, the
  lowest free RAM during a request is 21.2 to 21.5 GiB below that at the start. AGENTS.md rule 8 asks for about
  24 GB of free RAM before a run.
- Docs review after EXP-0019 and EXP-0020: docs/RUN.md (24 GB of free RAM at the start, a problem row for low free
  RAM), docs/BENCHMARK.md (the free RAM, the copy limit, a comparison in three parts, a check that a change keeps
  the output), docs/LIMITATIONS.md (the CUDA 12.9 and 13.0 byte-store fault, the test tools, the first request after
  a start, 512K with the KV cache in RAM), README.md, and docs/STYLE.md (the terms "KV cache" and "KV streaming").

### Fixed

- The Release build wrote the full path of `strata.pdb` into `vagastrata.exe`. This path contains the build folder,
  which can contain the user name. Now the program contains only the file name (`/PDBALTPATH:%_PDB%` in
  `engine/CMakeLists.txt`). The instructions and the CUDA code do not change: only 354 references to read-only data
  change, because that data moves by 64 bytes (56 bytes for 4 references) [V] (2026-12-06).

## [2026.12.5] - 2026-12-06

The first public version, and the first under the name VagaStrata. Upstream base: v0.2.27 (117c554a8) with the nine
ports of 2026.12.4; the engine code is that of 2026.12.4.

### Changed

- `LICENSE`: a copyright line for the VagaStrata changes (Khaki Khameleon) under upstream's line.
- docs/NEW_MODEL.md restores a removed family from upstream's v0.2.27 tag, so it works in any clone.
  docs/UPSTREAM.md: how to set up upstream in a clone.
- `vaga/upstream_digest.py` also works in a clone without upstream's history (it starts at the "Reviewed up to"
  row).
- The fork's name is VagaStrata (was StrixStrata, decision D-019): the programs `vagastrata.exe` and
  `vagastrata-vision.exe`, the tools folder `vaga/` (was `strix/`), the build folders `build/vaga-q4_lite` and
  `build/vaga-vision`, the build settings `VAGA_CUDA` and `VAGA_JOBS` (in `vaga/local.cmd`), and the API model name
  `qwen4-35b-a3b-vaga`. Upstream's internal names stay. The records of earlier versions
  below use the new names; the rows of `research/data` keep the names under which they were recorded.
- README.md: the speed of 2026.12.4 through the API server (EXP-0017, EXP-0018), pictures, and the dated comparison
  with llama.cpp b12974.

### Fixed

- `vaga/bench.py` recorded the full path of the llama.cpp log in `engine_log`; it records the file name now. Three
  rows of `research/data/bench.jsonl` are corrected.

## [2026.12.4] - 2026-12-06

Upstream base: v0.2.27 (117c554a8), plus the seven ported commits of 2026.12.3 and two commits of upstream `main`
after v0.2.28 by Niko1221: `f9f5e3599` and `ab98cf3af` (EXP-0018). The engine changes in
`engine/src/core/expert_source.cpp` and `engine/src/platform/memory.cpp` (EXP-0017).

### Added

- `vaga/bench_warm.py`: compares two setups on a warm server. Sessions run in a balanced order (A, B, B, A, A, B);
  each session sends 2 warm-up requests and 6 measured requests (about 4,100 prompt tokens, 128 written tokens) and
  reads the engine's own clock. The change is that of the session means, with its 95% range (Welch's t). Before each
  session the script waits for 21 GiB of free RAM (`--min-free-start-gib`): in a test session with 19.9 GiB at the
  start, free RAM fell to the 1.5 GiB limit of the RAM guard. Results: `research/data/bench_warm.jsonl`. It prints a
  note when a setup has no `--resident-budget-gib` (EXP-0016).
- research/EXP-0018: pictures in the run config. The answers are correct (4.6 to 6.6 s with the reader start, 1.4 s
  from the cache), and a reader that cannot start gives HTTP 503 for the picture while text still works. The loaded,
  idle CPU reader lowers the write speed by 8.8% and the read speed by about 3% (its 0.98 GiB of RAM; no CPU, no GPU
  memory).
- research/EXP-0017: the RAM copy and the shared GPU memory pool. All GPUs of the laptop share one pool of 18,311
  MiB, and the engine maps 0.49 GiB after the RAM copy. A copy 1.04 GiB larger writes 19% faster.
- research/EXP-0016: the resolution of the warm-server benchmark. An A/A comparison (the 256K run config with a
  14 GiB RAM copy, 3 + 3 sessions) gives a 95% range of ±2.4% for the read speed (one-shot runs: 5 to 22 points
  wide) and of −8.4 to +7.3% for the write speed (no better than one-shot runs: the write speed falls about 7% in a
  session). The warm server reads 44% faster than the one-shot runs (1,067 against 743 tok/s). A new start failure:
  with 22.9 GiB of free RAM, the full RAM copy (16.14 GiB) is larger than the GPU's shared WDDM segment, and the
  next GPU allocation fails (upstream #3725 cuts the copy only with two or more GPUs).

### Changed

- The server (ported from upstream `main` after v0.2.28, by Niko1221; EXP-0018): `f9f5e3599`: "Read pictures off"
  means no reader, the reader comes from the engine in use, and a reader that cannot start never stops the engine;
  `ab98cf3af`: its tests (the part for upstream's `.strata` picture work left out). docs/RUN.md and
  docs/LIMITATIONS.md give the cost of the loaded reader.
- Pictures in the run config: the elastic CPU reader with a 60 s idle time. With the 256K and the 128K run config,
  the test picture gave a correct answer (6.9 and 5.9 s with the reader start), and the reader stopped about 60 s
  after the picture (EXP-0018). docs/RUN.md shows the 60 s.
- `vaga/upstream_digest.py` lists the commits and the releases after the "Reviewed up to" commit of
  research/upstream.md (`--since` gives another start, also a tag), names the files that each commit changes in the
  parts that we keep, and marks the commits that our history already holds (`cherry-pick -x`). On 2026-12-06 it
  lists 0 commits after the review; from the last merge it lists 83, with the 7 ports marked.
- `vaga/bench_compare.py` gives the 95% range of each change (Welch's t over the runs). The one-shot comparisons
  of EXP-0011, EXP-0013 and EXP-0015 (3 runs of each setup, 4,096-token prompts) have a write-speed range 14 to 45
  percentage points wide, and a read-speed range 5 to 22 points wide.
- docs/BENCHMARK.md: the warm-server comparison, its resolution, the 95% range, and a fixed RAM copy
  (`--set-arg=--resident-budget-gib=14`) for both setups. docs/UPSTREAM.md: set the "Reviewed up to" row after a
  review. docs/LIMITATIONS.md: the 32K-token server check passed with 19.6 GiB of free RAM (7 of 7); no start with
  much free RAM (one GPU). docs/ROADMAP.md: a more precise write-speed measurement is a "Next" item.
- After the fix of the start failure (EXP-0017): docs/LIMITATIONS.md says that the RAM copy is at most about 15 GiB
  here; docs/ROADMAP.md has "More experts in the RAM copy" in "Next"; docs/BENCHMARK.md says why a benchmark sets the
  RAM copy; research/upstream.md lists the new engine changes.
- The programs are named `vagastrata.exe` and `vagastrata-vision.exe` (were `strata.exe` and `strata-vision.exe`):
  `vaga\build.cmd` and `vaga\build_vision.cmd` rename them after the build. The CMake targets keep upstream's names,
  so that upstream commits still apply. The server's name check (`server.py`, "generic engine") concerns only
  removed model families.
- `vaga/upstream_digest.py` does not list `engine/src/image` as a kept path. `vaga/README.md` names the picture
  reader `vagastrata-vision.exe`. docs/NEW_MODEL.md: the steps to restore a removed family after Phase B1.
  docs/UPSTREAM.md: a conflict in a removed folder (`engine/src/q4lite`, `terminal/tools/image`) is solved with
  `git rm`.
- docs/ROADMAP.md, the order of "Now": (1) the upstream digest lists only new commits, and a warm-server benchmark;
  (2) pictures in the run config; (3) the CPU expert path as one item for speed and quality, with a profile of the
  expert pool first. "Next": measure the KV format, the draft layer and llama.cpp in one session.
- research/upstream.md: the review of the 60 upstream commits after v0.2.28 (3 can help: `f9f5e3599`, `de8d8c508`,
  `162e5e90c`), a "Reviewed up to" row, and #8285 on the watch list.

### Removed

- Phase B1 ([ROADMAP](docs/ROADMAP.md), decision D-018): 317 files and 89,206 lines that the build does not compile
  and the server does not run or import (3,235 to 2,918 files). The engine does not change: the build only links the
  same object files again. The git history keeps the removed parts; [NEW_MODEL.md](docs/NEW_MODEL.md) tells how to
  restore a family.
  - Upstream's separate `.strata` engine (`strata-q4-lite`), 80 files: `engine/src/q4lite`, its tests and headers,
    `engine/include/strata/ling32` (only these tests used it) and 7 KV test scripts in `engine/tests/qwen4/kv`.
  - The picture generator (`strata-image`, Qwen-Image 2.1, decision D-017), 119 files: `engine/src/image`,
    `engine/include/strata/image`, the picture-generation tools `terminal/tools/image` and 13 tests. The picture
    reader (`terminal/tools/vision`) does not use them.
  - The merge tools `vaga/sync_upstream.py` and `vaga/removed.txt` (decision D-018).
  - 116 tests, test data, mock engines and tools of the removed families (Qwen3.6, and Ornith-1.5 on its engine;
    Inkling 2; Hy4-Flash; Ling 3.2) and backends (SYCL, Metal, DGX Spark). Step B2 removes the server and Control
    code of these families.
  - 10 lines of `.gitattributes` and 26 entries of `tools/no_ggml_allowlist.txt` that named removed files (Docker,
    Apple tools, Metal, SYCL, the picture-generation tools).
  - Checks (decisions D-016 and D-018): the build only links again, and `vagastrata.exe` keeps its size. The full Python
    check: `py-tests` 3,760 passed, 0 failed; `py-serve` 2,232 passed, 3 failed (was 59): `test_server_script_mode.py`
    and two picture-reader tests that pass when they run alone (a log file that a stand-in engine holds open);
    `py-tools` 1,812 passed, 3 failed: the 2 known failures of `test_exit_with_parent.py`, and the settings register
    (see Fixed). `vaga/server_check.py`: 5 of 5 checks passed. Its optional 32K-token prompt check stopped at the
    test RAM guard (17.9 GiB of free RAM at the start; docs/LIMITATIONS.md).

### Fixed

- The engine (Windows, one GPU): the server did not start when much RAM was free (EXP-0016). Page-locked memory goes
  to a pool of shared GPU memory that all GPUs share (18,311 MiB here). The engine filled it with its whole RAM copy
  (16.14 GiB), and the next GPU allocation failed. Upstream's cut (#3725) ran only with two or more GPUs and not for
  the whole copy, and its DXGI budget did not count the 1.4 GiB of the desktop on the integrated GPU. Now the copy
  fits the pool's free part (read from DXGI and the PDH counters) minus 1 GiB for one GPU
  (`engine/src/core/expert_source.cpp`, `engine/src/platform/memory.cpp`; research/EXP-0017). With 22.5 GiB of free
  RAM, the copy is 15.04 GiB, the server check passes 7 of 7, and against 2026.12.3 with `--resident-budget-gib 14`
  the warm benchmark gives write +19.3% (95% range +14.0 to +24.7%) and read +3.9% (+0.1 to +7.7%). When free RAM
  limits the copy, it does not change (11.98 against 12.06 GiB with 18.6 GiB free). The yardstick result is
  byte-identical to that of 2026.12.3.
- research/upstream.md gave the tag object of v0.2.28 (`ea6895db0`) as its commit. The commit is `e654c3151`.
- `terminal/data/settings-register.json` lists the four switches of the v0.2.28 ports (`STRATA_PF_FUSED_KQD`,
  `STRATA_GR_DOWN_RPW`, `STRATA_GDN_TC_TILES4`, `STRATA_PF_S120_MID_ALL`), with upstream's entries. The ports kept our
  register, so `tools/test_settings_register.py` failed; the full Python check of Phase B1 found it. docs/UPSTREAM.md
  names this test for a port that adds a switch.

## [2026.12.3] - 2026-12-05

Upstream base: v0.2.27 (117c554a8), plus seven ported commits of v0.2.28 by Niko1221: `cc169b5ea`, `0f5334576`,
`b1808a0f4`, `f0193c5da`, `ba384c847`, `9f7f0a994` and `2bdd134a2` ([EXP-0015](research/EXP-0015-ports-0.2.28.md)).

### Added

- research/EXP-0015: the ports of v0.2.28. The decode output is bit-identical; the new prompt path agrees better with
  the decode path (mean KL 0.016 against 0.034); write +7.9% and read +1.5% (medians, within the noise); the server
  check passes and reads the test picture correctly.
- Decision D-018: port the useful upstream commits (`git cherry-pick -x`) instead of merging upstream releases.
  research/upstream.md has the review of v0.2.28: 8 commits to port or to try, the others rejected with a reason.
- Pictures: `vaga/build_vision.cmd` builds the picture reader `strata-vision`; research/EXP-0014 tests it with the
  model's `mmproj-F16.gguf` (recorded in `research/models.md`): correct answers, about 2 s and 1 GiB of RAM for each
  picture on the CPU. docs/RUN.md section 7 shows the run config. Decision D-017 replaces D-003: the picture reader
  is `terminal/tools/vision`; `engine/src/image` is an unused picture generator.
- research/EXP-0012: where the engine loses precision. The 12 speed defaults for sm_120 and the upstream #8017 and
  #7916 switches are bit-exact; our model does not use the 4-bit prompt path; llama.cpp shows the same sensitivity on
  plain text; the KV formats (int8, fp8) do not change the perplexity significantly; experts on the GPU give a
  significantly lower perplexity than experts on the CPU (−2.5%). Raw data: `research/data/yardstick.jsonl`.
- research/EXP-0013: three upstream switches in the run config. `STRATA_DF_PLE=1`, `STRATA_GRAPH_PRIO=1` and
  `STRATA_LFUSE_PAIR=0` are bit-exact and not slower; `STRATA_ADAPT_OVERLAP_RESIDENT=1` gave no clear result.
- Decision D-016: run the checks that match the change; the full Python check only after an upstream sync.
- `vaga/yardstick.py`: the `prompt` and `pcompare` modes (the batched prompt path), and a paired test in `compare`
  (the perplexity change per run with its 95% range and t).

### Changed

- The engine (ported, EXP-0015): the prompt path reads the UD-IQ4_XS experts on the fused tensor-core kernels
  (`STRATA_PF_FUSED_KQD`, on by default for compute capability 12.0); the hyper-connection down kernel of a GGUF run
  takes one row per warp at T=1 (`STRATA_GR_DOWN_RPW`). The server: a Qwen4 GGUF run keeps its picture reader.
- The upstream process follows D-018. docs/UPSTREAM.md: a review and a port replace the sync. docs/ROADMAP.md: the
  plan in order (the ports of v0.2.28, Phase B1, pictures, the CPU expert path) and Phase B in steps B1 to B5.
  AGENTS.md: the commands, rule 4 (keep the paths of the code that we compile) and rule 11 (the full Python check
  after a change to many Python parts). docs/NEW_MODEL.md, README.md and vaga/README.md follow.
- The int8 KV cache claims of EXP-0010 are corrected in LIMITATIONS, BENCHMARK, ROADMAP and EXP-0010: its +0.9%
  perplexity is not significant (t +1.3). docs/ROADMAP.md: the first item is now the precision of the CPU expert path.
- AGENTS.md rules 5 and 11 follow D-016; rule 5 points to the yardstick instead of the near-tie test.
- `vaga/bench_ab.py` pairs the runs by prompt length when A and B differ in more than their labels (it printed no
  table for such an A/B before).

## [2026.12.2] - 2026-12-04

Upstream base: v0.2.27 (117c554a8). The engine changes in one file (`engine/src/core/expert_source.cpp`).

### Added

- research/EXP-0011: the cause of the `pinned-memory-exhausted` starts (a refused page-locked allocation of the RAM
  copy keeps its commit charge), the engine fix, and a third reason why the answers change between requests: the
  PCIe share, which the engine measures in the first request.
- Decisions D-014 (the yardstick is the quality check: evaluate the numbers, do not reject a change for a KL above 0
  alone) and D-015 (keep the adaptive tier and the measured draft costs in the run config; the answers can change
  between requests). docs/BENCHMARK.md: how to read a yardstick result, with the reference numbers of EXP-0010.
- `vaga/yardstick.py`: runs upstream's quant quality yardstick (`terminal/tools/quant_quality.py`: top-1
  agreement, KL and perplexity on 5 texts of 1,000 tokens, teacher-forced). It changes a copy of the run config and
  the yardstick's fixed options (for example `--set-arg=--kv=int8`), and puts the CUDA folder on PATH.
- research/EXP-0010, parts 3 to 5: the answers change between requests because of the adaptive tier and the draft
  policy, not prompt reuse; without them they are bit-identical. The KV format alone changes the first token of a
  test prompt. Yardstick: the int8 KV cache gives 93.4% top-1 agreement with fp16 and 0.9% more perplexity. The cause
  of the `pinned-memory-exhausted` starts: a failed page-locked attempt keeps its commit charge.
  Raw data: `research/data/repeat.jsonl` and `research/data/yardstick.jsonl`.
- `docs/NEW_MODEL.md`: how to try a new model (a new Qwen4 shape, a restored upstream family, or llama.cpp first).
- `research/models.md`: the model files on this machine, with SHA-256, so that no model is downloaded twice.
- Decisions D-011 (serve the models chosen for this machine, not one model) and D-012 (protect the hardware).
- `vaga/bench.py` measures llama.cpp too (engine `llama`: `llama-server`, the model's own tokenizer). Each run
  records the GPU temperature (start and peak), the mean SM clock and the Windows commit limit, and starts after a
  cool-down to 55 C.
- `vaga/bench_ab.py`: two setups in a balanced order (A, B, B, A, A, B), then the comparison.
  `vaga/bench_compare.py --pair prompt` compares two engines or two models.
- research/EXP-0008: VagaStrata 2026.12.1 against llama.cpp b12974, balanced: write +31%, read 4.2 times.
- Decision D-013: quality before speed (also AGENTS.md rule 12).
- research/EXP-0010, part 2: in one server, the same prompt gives other first-token probabilities in each request,
  the same in two processes, also without the GPU expert cache. Prefix reuse is the main suspect.
- `vaga/quality_check.py`: a quality gate of two engines on 8 chat prompts (first difference, near-tie test, mean
  log-probability difference, prompt token counts). research/EXP-0010: VagaStrata 2026.12.1 against llama.cpp
  b12974 fails it: VagaStrata's first-token probabilities change between runs; the cause is open.
- research/EXP-0009: an expert profile from 14 traced prompts. No gain (write +2%, read -11%); the run config
  keeps the uniform profile. `vaga/bench.py` now also waits for 18 GiB of free commit before a run.
- research/EXP-0006 (done): a profile of one token at 256K. The CPU expert pool takes 36% of each token (48% with
  the draft layer) at about a quarter of the RAM bandwidth; the GPU cache work does not overlap it; E-cores do not help.

### Changed

- The goal in README.md, AGENTS.md, docs/ROADMAP.md and docs/LIMITATIONS.md follows D-011. AGENTS.md has a
  hardware rule (D-012).
- `vaga/repeat_check.py`: `--drop-arg`, `--set-arg` and `--env` as in `vaga/bench.py`. It compares all tokens,
  not only the first one, and writes one JSON line to `research/data/repeat.jsonl`, also for a failed start.
  `--label` is necessary.
- `vaga/quality_check.py`: `--a-drop-arg`, `--a-set-arg`, `--a-env` and the same for B change a copy of each run
  config. The run configs do not change, and a test writes the engine log to its own folder, not to the log of the
  run config. The server stops when free RAM falls below 1.5 GiB.
- docs/LIMITATIONS.md: the causes of the changing answers, the cost of the int8 KV cache, the cause of the
  `pinned-memory-exhausted` starts, and `--expert-cache 0` (it means `auto` with an expert profile).
- AGENTS.md rule 12 names the yardstick (D-014). docs/ROADMAP.md: the first item is now the source of the path
  differences; the KV format of the run config is a Next item.

### Fixed

- The engine on Windows: a start no longer stops with `pinned-memory-exhausted` after a refused page-locked allocation
  of the RAM copy. When the free commit is short, the engine allocates the copy first and registers it with the
  driver afterwards (EXP-0011). Measured: 9 of 9 starts ok (the old engine: 6 of 51 failed on 2026-12-04), the same
  output, the same write speed, 2.6% lower read speed.
- `vaga/quality_check.py` left the server and its engine running when the server did not become ready in time.

- `terminal/tools/make_profile.py` stopped at start (`conflicting option string: --n-layer`): our fork and upstream
  v0.2.26 both added `--n-layer`, and the merge kept both. Our duplicate is removed.
- `terminal/tools/iq_pack.py` stopped with `KeyError: 'qwen4exp.block_count'` on every GGUF that is not a
  `qwen4exp` file (our in-place code from upstream PR #7790). It now leaves out no block for such a file, as
  upstream does. The Qwen4 path does not change.

### Removed

- 43 more test files of removed parts. They import the removed packaging, update-feed, installer or Intel telemetry
  code, or test modules that Phase A removed. The full Python check found them (they stopped `py-tools` and
  `py-tests` at collection).
- 2 more test files and 5 test methods that read the removed packaging scripts, Metal, SYCL or Qwen3.6 files.
- The 63 tests of `py-tests` that read or ran removed files (the packaging install scripts, the desktop app, the
  Metal and SYCL setup scripts, the removed engines' sources, the feed tool). 3 files had no test left and are
  removed. All 63 passed on the tree before Phase A, and the rest of these files passes.

## [2026.12.1] - 2026-12-04

Upstream base: v0.2.27 (117c554a8).

### Added

- Benchmark tools: `vaga/bench.py`, `vaga/bench_compare.py` and the fixed prompt `vaga/bench/prompt.txt`.
- Upstream tools: `vaga/sync_upstream.py` with `vaga/removed.txt`, and `vaga/upstream_digest.py`.
- `vaga/server_check.py`: checks a running server (the model list, the effort levels, a known answer, a long
  prompt and a second turn from the prompt cache).
- Documents: README, AGENTS, this changelog, and `docs/` ROADMAP, LIMITATIONS, DECISIONS, STYLE, BUILD, RUN,
  BENCHMARK and UPSTREAM.
- `research/`: the experiments EXP-0001 to EXP-0006, `papers.md`, `upstream.md` and `data/bench.jsonl`.

### Changed

- Synced to upstream v0.2.27: official Qwen4 support, the Qwen4 speed changes (`STRATA_Q4_OPT`), the MTP
  SpecDecoder and upstream's fix of the QSA prompt kernels. Measured at 256K context
  ([EXP-0005](research/EXP-0005-sync-0.2.27.md)): write speed +26 to +40% without the draft layer and +2 to +3%
  with it; read speed +3 to +30%.
- `vaga/build.cmd` builds the shape `q4_lite`.
- The branch `base-0.2.25` keeps version 2026.12.0 (the old base) as a fallback.

### Removed

- The shape `q4_35b`. It is equal to `q4_lite`, and only the name `q4_lite` compiles the Qwen4 speed changes.
- Our reasoning-effort patch in `serve`. Upstream `serve/qwen4_dialect.py` maps the same words in the same way.
- Phase A1: the desktop app (`app/`), the packaging, Docker and Nix files, the release tools, and the installer
  wrappers `START-HERE.bat`, `UPDATE.bat` and `setup.sh`, with their tests.
- Phase A2: the upstream documents (2,588 files in `docs/`), the GitHub files (`.github/`: 13 workflows, issue
  templates, the sponsor file), `SUPPORTERS.md`, `tools/layout/` and `tools/research/`.
- Phase A3: the SYCL (Intel Arc), Metal (Mac) and DGX Spark engines (`engine/sycl`, `engine/metal`,
  `engine/spark`), with their CMake parts and tests.
- Phase A4: the Qwen3.6, Inkling 2, Hy4-Flash and Ling 3.2 engines (`engine/src/qwen35`, `inkling2`, `hy4flash`,
  `hy4flash_gguf`, `ling32`), their headers, tests and CMake parts, and `tools/hy4*`. `strata.exe` is 40.9 MB
  (was 45.1 MB).
- Phase A in total: 8,715 to 3,264 files, and 1.39 million fewer lines. C++/CUDA (without `third_party`) is now
  about 354,000 lines; Python about 333,000 lines.

## [2026.12.0] - 2026-12-04

Upstream base: v0.2.25 (781d7d55a).

### Added

- Qwen4-35B-A3B support from upstream pull request #7790: the merged GGUF tensors are read in place, the in-file
  MTP block, the `qwen4` tokenizer and the reasoning-effort words.
- The fix of the QSA prompt kernels from upstream pull request #7835.
- The shape `q4_35b` and `vaga/build.cmd`.
