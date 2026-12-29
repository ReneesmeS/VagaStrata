# Writing style

The docs in this repository use the rules of ASD-STE100 Simplified Technical English (STE).
STE makes text short, clear and easy to translate.
This page gives the rules that we use and the approved terms.

## Rules

### Sentences

- Write a maximum of 20 words in a procedure sentence.
- Write a maximum of 25 words in a descriptive sentence.
- Write one instruction in each sentence.
- Write a maximum of 6 sentences in a paragraph.
- Use the active voice. For example, write "The engine reads the file", not "The file is read".
- Use the simple tenses: present, past and future.

### Procedures

- Write each step as a command: "Build the engine", not "You should build the engine".
- Put the condition first: "If the build fails, read `build.log`."
- Number the steps.
- Put a warning or a caution before the step that it applies to.
  Start it with a command, then give the reason.

### Words

- Use one term for one thing, and the same term every time. The glossary below gives the terms.
- Use the article ("the", "a") and the verb. Do not drop small words to make a sentence shorter.
- Do not use a word ending in "-ing" as a noun when a simple noun or verb is available.
  For example, write "the read speed", not "the prompt processing".
- Use the simple word: "use", not "utilize"; "start", not "initiate"; "help", not "facilitate".
- Do not put more than three nouns in a row.

### Numbers and claims

- Give a measured number with the hardware, the settings and the date of the measurement.
- Make no claim without a measurement. Mark an estimate as an estimate.
- Mark the source of a claim: **[V]** we measured or read it, **[C]** a claim by others that we did not
  reproduce, **[E]** our estimate.

### Exceptions

- Code, commands, file names, options and error text stay as they are. Put them in `code` format.
- Tables can use short phrases instead of sentences.

## Public text

This repository is public. Write only technical facts.

- Do not write personal names, user names, e-mail addresses, home folder paths or the names of local files.
- Use placeholders for local paths and names, for example `<model folder>`, `<pack>` and `<run config 256K>`.
- Describe the run config of docs/RUN.md, not a personal setup.
- Write a decision as a technical statement with its reason.
  For example: "Decision: remove SYCL. Reason: no test hardware."
- Credit upstream authors by their public user name and pull request number.

## Glossary

Use the term in the first column. Do not use the words in the last column.

| Term | Meaning | Do not use |
|---|---|---|
| write speed | Generated tokens per second (decode) | TG, decode speed, generation speed |
| read speed | Prompt tokens per second (prefill) | PP, prompt processing, prefill speed |
| first-token time | Time from the request to the first new token | TTFT (except in tables) |
| expert | One routed feed-forward block of the MoE layer | |
| expert cache | The expert slots in VRAM | GPU expert pool |
| RAM copy | The experts in page-locked RAM (`--resident-experts`) | resident pool, arena |
| KV cache | The keys and values that the attention layers keep for each token of the context | K/V (except in engine logs) |
| KV streaming | The KV cache in page-locked RAM, with 20,480 cells of each attention layer in VRAM (`--kv-resident`) | |
| n-gram table | `per_layer_token_embd` in shard 2 of the GGUF | PLE table, engram |
| drafter | The part that proposes tokens for the main model to check: DFlash2 or the draft layer | speculator |
| draft layer | The MTP layer of the model file, one of the two drafters | MTP sidecar |
| adaptive tier | The engine part that moves often-used experts from the RAM copy into the expert cache (`--adapt-swaps`) | adaptive swaps (except in code) |
| prompt lookup | Drafts from an earlier repeat of the text (`--suffix-draft`) | suffix drafts (except in code) |
| verify window | The tokens that the engine reads in one decode step (1 to 8, or up to 16 in a copy window) | window (alone) |
| copy window | A verify window with drafts from an earlier repeat of the text (`--lookup-max-t`) | |
| yardstick | The quality measurement of `vaga/yardstick.py`: top-1 agreement, KL and perplexity on fixed texts | |
| shape | The model dimensions that are compiled into the engine (`STRATA_GEOMETRY`) | geometry (except in code) |
| pack | The folder with the tensor index, the tokenizer and the draft layer | |
| run config | The JSON file that `serve.server --config` reads | launch config |
| upstream | The Strata repository that this fork comes from | original, parent |
| sync | Merge a new upstream release into this fork | rebase, update |
