# EXP-0033: How often does the engine read its own reply again?

- **Date:** 2026-12-27
- **Status:** done; checked with the model on 2026-12-28
- **Result:** In 41 of 380 follow-up requests (11%), the engine read the whole last reply again: 85,922 tokens and
  about 87 s together, 2.1 s for each case and 11 s for the longest. Long replies are affected more often. The server
  now avoids eight causes of this. With the
  model, 134 of 136 follow-ups continue exactly; before the changes, 68 did.
- **Question:** A follow-up request holds the conversation so far. The engine keeps its state, so it needs to read only
  the new text. How often does that fail, what does it cost, and why?

## Method

The source is an engine log with 410 requests and prompts of up to 107,000 tokens. The engine writes one line for each
request: the tokens of the prompt, the tokens that it reused, the tokens that it read, and the time. No run of the model
was necessary.

- A request is a follow-up if its prompt is longer than the one before in the same start of the engine, and if it
  reused at least half of the prompt before. Prompts of 200 tokens or less do not count.
- The reply was read again if the engine reused more than 8 tokens less than the old prompt and the old reply together.
- The time is the read time of the request, multiplied by the share of the reply in the tokens that it read.

## Results [V]

| Item | Value |
|---|---:|
| Requests in the log | 410 |
| Follow-ups | 380 |
| Follow-ups that reused the whole reply | 339 |
| Follow-ups that read the reply again | 41 |
| Tokens read again | 85,922 |
| Time for them, all together | 87 s |
| Mean time for each case | 2.1 s |
| The longest case (a reply of 12,785 tokens) | 11 s |

In each of the longest cases, the engine reused the old prompt except for its last 4 tokens. So it went back to the
checkpoint at the end of the old prompt.

| Length of the reply (tokens) | Follow-ups | Reply read again |
|---|---:|---:|
| 1 to 49 | 40 | 0 |
| 50 to 199 | 130 | 6 (5%) |
| 200 to 799 | 97 | 8 (8%) |
| 800 to 1,599 | 45 | 9 (20%) |
| 1,600 and more | 68 | 18 (26%) |

The share grows with the length. That fits a fixed risk for each written token, about 1 in 8,000 [E]. But long replies
also hold more and longer tool calls, so the table does not prove one cause.

## Why

Qwen4 has Gated DeltaNet layers. Their state is a sum over all tokens, and the engine cannot take tokens out of it. If
the new prompt differs from the old text at one token inside the reply, the engine goes back to its last checkpoint.
That is the end of the old prompt, so it reads the whole reply again.

Eight causes are in the code of the server [V]. Tests with a stand-in for the engine show each of them:

| Cause | Example | Change |
|---|---|---|
| The model splits a text otherwise than the tokenizer | The model writes `那` and `也是`, the tokenizer has one token for the three characters (upstream report #9193) | The server keeps the tokens that the model wrote (`terminal/serve/held_tokens.py`; upstream has only open reports: #11149, #8166) |
| The model writes white space beside a tag | A line break before `</think>` or `<tool_call>`: the template of Qwen4 trims both ends of the thinking and of the answer | The server keeps the tokens that the model wrote, in the turns of the assistant only (`held_tokens.py`) |
| A tool call stands right behind a code block | The template writes nothing between an answer and its call, so the model writes the tag `<tool_call>` directly after the closing fence. The parser took the tag for text of the answer, and the next prompt had it twice | The tag belongs to the call (our own rule; upstream has the same fault) |
| The reply quotes a tag | A page about the format, or a sentence with `<tool_call>`. The model writes the tag as text, and the server made it the control token in the next prompt | For Qwen4, a tag in a reply is text. When the model wrote the control token itself, the kept token comes back (`held_tokens.py`) |
| A value of a tool call has another spelling in the history | The model writes `True`, the client sends `true` | The server keeps the text that the model wrote (upstream #9857) |
| The arguments of a tool call have another order | A streamed call reaches the client with its text arguments first | The server keeps the order (upstream #9857) |
| The client drops the thinking | Many clients do not send `reasoning_content` back | The server puts its own thinking back (upstream #10018, #11314) |
| The server closes a thinking that is too long | Line breaks around `</think>` that the template does not write | The text of the Qwen4 template (upstream #8562) |

The log does not hold the text or the tokens of the requests, so it cannot say which cause each of the 41 cases had. The
client of this log probably sends the thinking back, because 89% of the replies were reused [E]. A client that changes
or shortens its history on purpose still causes a read, and must.

## Checks without the model [V]

The checks use the tokenizer and the template of the model, and a stand-in for the engine that writes a given reply.

- **Another split.** A conversation of 102,461 tokens, in which 5 to 3,493 tokens got another split, continues exactly
  what the engine holds. The text is the same. It takes 5 to 18 ms.
- **White space.** 12 forms of a reply (white space beside each tag, two calls, text before a call), three times in a
  row, from a client that sends the thinking back and from one that drops it. The next prompt continued what the engine
  holds in 24 of 24 cases. Before the changes, it did in 3 of 24.
- **An agent of 17 requests.** The number of tokens that the engine must read, for all requests together:

| The client | The model writes before `</think>` | Before | Now |
|---|---|---:|---:|
| sends the thinking back | nothing | 1,656 | 1,656 |
| sends the thinking back | a line break | 4,264 | 1,656 |
| drops the thinking | nothing | 2,200 | 1,656 |
| drops the thinking | a line break | 2,200 | 1,656 |

A client that drops the thinking pays for this with a longer prompt: 4,264 tokens at the end, not 2,200. When the prompt
fills 85% of the context, the server leaves all of the kept thinking out.

## With the model (2026-12-28) [V]

Agent conversations with four tools through the server, UD-IQ4_XS, the run config of RUN.md at 256K, with the streaming
API. The engine wrote its tokens to files (`STRATA_DUMP_TOKENS_DIR`): 123 replies.

**What the model writes.** Each tag of a real call is a control token. A tag that the model quotes is text: 349 of 358
quoted tags. The other 9 are `<tool_call>` as the control token, in two replies. No quoted `</tool_call>` (91) and no
quoted `</think>` (62) was a control token.

**Tool calls.** 44 of the replies have a call. The server before these changes read 34 of them right. Of the other 10:

- 6 files with XML elements or quoted calls arrived cut, as complete files;
- 2 pages about the format had no end, so the client got arguments that are not valid JSON;
- 1 page ran three calls that it only quotes (`read_file` two times, `list_directory`), and 1 page became two files.

All 44 are right now. A call that begins with the control token ends at the control token that closes it, and everything
between them is one call (`OutputParser.feed_tag`; `STRATA_CALL_TAGS=0` turns it off). In 85,000 random calls with
hostile pages, 99.8% came out exactly, and no quoted call ran. The others quote the start of a parameter that the call
itself still has to set.

**Follow-ups.** Each recorded reply went back to the server, from a client that keeps the thinking and from one that
drops it. The next prompt continued what the engine holds in 134 of 136 cases. Before, it did in 68.

## Next step

Port upstream's rule that the control token `</think>` always ends the thinking (`046799b28`). The model never quoted it
as a control token here.

## Switches added

`STRATA_REPLY_TOKENS=0`, `STRATA_CALL_TAGS=0`, `STRATA_TOOL_ARGS_AS_WRITTEN=0` and `STRATA_RESTORE_REASONING=0` give the
old behaviour. The third is upstream's.
