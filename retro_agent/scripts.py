"""STEPS scripts: spacing stop conditions the way RetroArch parses them, and cutting long scripts
into requests RetroArch accepts (at most MAX_FRAMES frames and MAX_STEPS steps each)."""
from __future__ import annotations

import re

from retro_agent.retroarch import MAX_FRAMES


def _space_conditions(script: str) -> str:
    """RetroArch wants "stop b00 == 1"; accept "stop b00==1" too by spacing the operator in stop/until steps."""
    steps = []
    for step in script.split(";"):
        if re.match(r"\s*(stop|until)\b", step):
            step = re.sub(r"\s*(==|!=|<=|>=|<|>)\s*", r" \1 ", step)
            # RetroArch reads a value as decimal or 0x hex: "1a" didn't parse (session 97). A bare value
            # with hex letters can only mean hex, so give it the 0x.
            step = re.sub(r"(==|!=|<=|>=|<|>) ([0-9]*[a-fA-F][0-9a-fA-F]*)\s*$", r"\1 0x\2", step)
        steps.append(step)
    return ";".join(steps)


MAX_STEPS = 32   # steps in one STEPS request


def _split_script(script: str) -> list[list[str]]:
    """Cut a script into requests of at most MAX_FRAMES frames and MAX_STEPS steps, at step boundaries
    (a run or press longer than what is left is cut in two). Every part repeats the script's stop
    steps, and keeps one step free for play's guard. An until step starts a request of its own, taking
    any checkpoint waiting before it: RetroArch refuses a request with no run, press or until step
    (a lone checkpoint part failed in session 97)."""
    steps = [s.strip() for s in script.split(";") if s.strip()]
    stops = [s for s in steps if s.startswith("stop")]
    room = MAX_STEPS - len(stops) - 1
    parts: list[list[str]] = []
    cur: list[str] = []
    used = 0      # frames RetroArch counts for this part
    presses = 0   # press steps in this part

    def flush():
        nonlocal cur, used, presses
        if cur:
            parts.append(cur)
        cur, used, presses = [], 0, 0

    for step in steps:
        if step.startswith("stop"):
            continue
        if step.startswith("until"):
            waiting = [] if used else cur   # checkpoints with no frames yet ride along with the until
            if used:
                flush()
            parts.append(waiting + [step])
            cur, used, presses = [], 0, 0
            continue
        m = re.fullmatch(r"(run|press\s+\d+\s+\S+)\s+(\d+)", step)
        if not m:   # checkpoint, or something RetroArch will judge itself
            if len(cur) >= room:
                flush()
            cur.append(step)
            continue
        head, n = m.group(1), int(m.group(2))
        is_press = head.startswith("press")
        while n > 0:
            # RetroArch counts one more frame for every press after a request's first (measured live:
            # three 100-frame presses leave room for run 237, not 240), which broke a 540 split in session 99
            extra = 1 if is_press and presses else 0
            if used + extra >= MAX_FRAMES or len(cur) >= room:
                flush()
                extra = 0
            take = min(n, MAX_FRAMES - used - extra)
            cur.append(f"{head} {take}")
            used += take + extra
            presses += is_press
            n -= take
    if cur and not used and parts:
        parts[-1].extend(cur)   # trailing checkpoints join the last part
    else:
        flush()
    return [part + stops for part in parts] or [stops]
