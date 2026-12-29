"""The drafter of an engine start. The run config names it in "args" (docs/RUN.md), and the server uses these options as they are written.

Two things are left for the server. A start with DFlash2 that ends before the engine is ready runs once more without a drafter (without_drafter), because the
drafter is the largest optional part in the graphics memory; a start with the draft layer does so only when the card was short of memory. And /metrics says which
drafter runs (engine_info)."""

from __future__ import annotations

from typing import Any

#: The engine options that only a drafter needs: option -> it takes a value. --spec is not one of them: without a drafter, the engine still looks ahead in the text.
FLAGS = {"--draft": True, "--draft-model": True, "--draft-conf": True, "--draft-mtp-spec": True, "--draft-fallback": True, "--draft-cap": True,
         "--draft-rule": True, "--draft-mtp-min-p": True, "--draft-tap": True,
         "--mtp": True, "--mtp-q4": True, "--mtp-hnorm": True, "--mtp-window": True, "--mtp-draft-vocab": True, "--spec-min-p": True, "--batch-mtp": False}

DIDNT_START = "DFlash2 didn't start"
SHORT_OF_VRAM = "the card was short of memory"

NAMES = {"dflash2": "DFlash2", "mtp": "the draft layer", "off": "off"}


def without_drafter(args: list[Any]) -> list[str]:
    """The arguments of the same start without its drafter (DFlash2 or the draft layer)."""
    out: list[str] = []
    items = [str(a) for a in args]
    i = 0
    while i < len(items):
        if items[i] in FLAGS:
            i += 2 if FLAGS[items[i]] and i + 1 < len(items) and not items[i + 1].startswith("--") else 1
            continue
        out.append(items[i])
        i += 1
    return out


def drafter_of(args: list[Any]) -> str:
    """The drafter that these arguments name: dflash2, mtp (the draft layer) or off. For the engine, `--draft auto` is DFlash2 with the draft layer beside it."""
    items = [str(a) for a in args]
    if any(pair in (("--draft", "dflash2"), ("--draft", "auto")) for pair in zip(items, items[1:])):
        return "dflash2"
    return "mtp" if "--mtp" in items else "off"


def unused_keys(cfg: dict[str, Any]) -> list[str]:
    """The keys of a run config that named a drafter for upstream's automatic choice and have no effect here. "drafting" has one value left: "off"."""
    out = [f'"{key}"' for key in ("dflash2", "draft_model", "draft_tap", "draft_vocab") if cfg.get(key) not in (None, "")]
    choice = str(cfg.get("drafting") or "").strip().lower()
    return out + ([f'"drafting": "{choice}"'] if choice not in ("", "off") else [])


def line(drafter: str, reason: str = "") -> str:
    """``drafting: DFlash2``, ``drafting: off (the card was short of memory)``."""
    return f"drafting: {NAMES.get(drafter, drafter)}" + (f" ({reason})" if reason else "")


def engine_info(args: list[Any], log_text: str = "", reason: str = "") -> dict[str, str]:
    """For /metrics: ``drafting`` is the drafter that runs (dflash2 | mtp | off), and ``drafting_note`` says why it is not the one of the run config ("" when it is).

    `reason` is why this engine was started without its drafter. With `--draft-fallback mtp` the engine itself can go on without DFlash2: its log
    (the lines of this start) then has no "DFlash2 drafter on"."""
    drafter = drafter_of(args)
    text = str(log_text or "")
    if drafter == "dflash2" and "--draft dflash2" in text and "DFlash2 drafter on" not in text:
        drafter, reason = ("mtp" if "--mtp" in [str(a) for a in args] else "off"), DIDNT_START
    elif drafter != "off":
        reason = ""
    return {"drafting": drafter, "drafting_note": line(drafter, reason) if reason else ""}
