"""MCP server: RetroArch (nightly, UDP commands) as tools for Claude, for any game with an adapter.

Run by Claude Code over stdio (see .mcp.json): `python -m retro_agent.server`. The game stays paused
between calls, so thinking time costs nothing in the game. RETRO_AGENT_GAME picks the game adapter
(games/<slug>/); its tools are added to the core ones below.

Environment: RETRO_AGENT_GUIDE=1 adds the guide tool; RETRO_AGENT_CHEATS=on adds write_memory and
the game's named cheats (every use logged in runtime/cheats.jsonl).
"""
from __future__ import annotations

import base64
import functools
import io
import json
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image
from PIL import Image as PILImage

from retro_agent import cheats, states
from retro_agent.game import Context, load
from retro_agent.retroarch import FRAMES, MAX_FRAMES, RetroArch
from retro_agent.scripts import _space_conditions, _split_script

os.environ.setdefault("RETRO_AGENT_ACTOR", "player")   # edits made through these tools are the player's

game = load()
mcp = FastMCP("retroarch")

# One game, one controller: players send several calls in one message (session 120 queued three `fight`
# calls at once), so every tool takes this lock and calls never interleave their button presses.
_game_lock = threading.RLock()
_mcp_tool = mcp.tool


def _locked_tool(*args, **kwargs):
    register = _mcp_tool(*args, **kwargs)

    def wrap(fn):
        @functools.wraps(fn)
        def inner(*a, **k):
            with _game_lock:
                return fn(*a, **k)
        return register(inner)
    return wrap


mcp.tool = _locked_tool
ra = RetroArch()

OLLAMA = os.environ.get("RETRO_AGENT_OLLAMA", "http://127.0.0.1:11434")
LOCAL_MODEL = os.environ.get("RETRO_AGENT_LOCAL_MODEL", "qwen3.6:35b-a3b")
STATE_LOG = Path(__file__).resolve().parent.parent / "runtime" / "state_log.jsonl"


def _frame(scale: int = 2) -> Image:
    path = ra.screenshot()
    img = PILImage.open(path)
    if scale > 1:
        img = img.resize((img.width * scale, img.height * scale), PILImage.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Image(data=buf.getvalue(), format="png")


def _next_frame_number() -> int:
    return 1 + max((int(p.stem) for p in FRAMES.glob("[0-9]*.png")), default=0)


def _state_text() -> str:
    try:
        st = game.read_state(ra)
    except Exception as e:  # a bad read must not hide the frame
        return f"(game state unavailable: {e})"
    if st:
        # logged with the next frame's number so state fields can be checked against frames later
        STATE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with STATE_LOG.open("a") as f:
            f.write(json.dumps({"t": time.time(), "next_frame": _next_frame_number(), **st}) + "\n")
    try:
        return game.state_text(ra, st)
    except Exception as e:
        return f"(game state unreadable: {e})"


def _with_frame(text: str, look: bool, scale: int = 2):
    extra = _state_text()
    text = f"{text}\n{extra}" if extra else text
    return [text, _frame(scale)] if look else text


ctx = Context(ra, _with_frame)


@mcp.tool()
def look(scale: int = 2):
    """See the game screen now (a fresh frame, scaled up) and RetroArch's status. Does not advance time."""
    extra = _state_text()
    return [ra.status() + (f"\n{extra}" if extra else ""), _frame(scale)]


@mcp.tool(description=f"""Press buttons together for some frames, let go, then run `wait` more frames (up to 3600);
the game pauses after.

buttons: one or more of a b x y l r start select up down left right, joined by "+" (e.g. "right+b").
{game.press_hint}
confirm_choice: some games refuse `a` on a choice that can't be undone unless this is True.""")
def press(buttons: str, frames: int = 4, wait: int = 20, look: bool = True, confirm_choice: bool = False):
    refusal = game.press_guard(ra, buttons.split("+"), confirm_choice)
    if refusal:
        return _with_frame(f"NOT PRESSED: {refusal}", look)
    frames = max(1, min(frames, MAX_FRAMES))
    wait = max(0, min(wait, 3600))
    first = min(wait, MAX_FRAMES - frames)  # press + run share one request's frame limit
    script = f"press 1 {ra._buttons(buttons)} {frames}" + (f"; run {first}" if first else "")
    out = ra.steps(script)
    if wait > first:
        out = ra.run(wait - first)
    return _with_frame(out, look)


@mcp.tool()
def wait(frames: int = 60, look: bool = True):
    """Let the game run with no input for some frames (60 = 1 second, up to 3600), then pause."""
    return _with_frame(ra.run(max(1, min(frames, 3600))), look)


@mcp.tool()
def play(script: str, look: bool = True):
    """Run a STEPS script, steps separated by ";", then pause. RetroArch runs at most 540 frames (9
    seconds) and 32 steps a request, so a longer script is sent as several requests, cut between steps
    (a long run or press is cut in two); its stop conditions apply to every part, and the script ends
    at the first part that stops. Steps:
    "run <frames>", "press 1 <buttons> <frames>", "until <addr> <op> <value>" (op: == != < > <= >=,
    addr is a hex memory offset; the value is decimal unless written 0x.., and a bare value with hex letters
    such as 1a is read as hex), "checkpoint", and up to four "stop <condition>" that end it early.
    Example: "press 1 down 16; press 1 down 16; press 1 a 4; run 30".
    The game may add its own stops (e.g. when a naming screen, shop, menu, choice or battle opens), so
    that queued presses don't run into a screen they weren't meant for.
    """
    script = _space_conditions(script)
    stops = [s for s in script.split(";") if s.strip().startswith("stop")]
    refusal, extra = game.play_guard(ra, script, 4 - len(stops))
    if refusal:
        return _with_frame(f"NOT RUN: {refusal}", look)
    extra = extra[:max(0, 4 - len(stops))]
    parts = _split_script(script)
    reply = ""
    ran = 0
    for i, part in enumerate(parts):
        part = part + [cond for cond, _ in extra]
        reply = ra.steps("; ".join(part))
        hit = re.search(r"^STOP (\d+)", reply, re.M)   # which stop step ended it ("STOP 2" has its own line)
        hit = int(hit.group(1)) if hit else 0
        m = re.match(r"\w+ (\d+)", reply)
        ran += int(m.group(1)) if m else 0
        if reply.startswith("STOPPED") and len(stops) < hit <= len(stops) + len(extra):
            reply += "\n" + extra[hit - len(stops) - 1][1]
        if not reply.startswith("DONE"):
            if len(parts) > 1:
                reply += f"\n(part {i + 1} of {len(parts)}, {ran} frames in all; the parts after it were not run)"
            break
    else:
        if len(parts) > 1:
            reply += f"\n(sent as {len(parts)} requests of up to {MAX_FRAMES} frames, {ran} frames in all)"
    return _with_frame(reply, look)


@mcp.tool()
def game_state() -> str:
    """Read the game's memory: what the game adapter knows (mode, location, party, battle...). Every
    press/wait/play reply already includes this."""
    return _state_text() or "This game has no state reader yet; use look."


@mcp.tool(description=f"""Read the game's memory. {game.memory_help} Returns a hex dump.""")
def read_memory(address: str, length: int = 16) -> str:
    addr = game.memory_offset(address)
    data = ra.read(addr, max(1, min(length, 4096)))
    lines = [f"{addr + i:05x}: " + data[i:i + 16].hex(" ") for i in range(0, len(data), 16)]
    return "\n".join(lines)


@mcp.tool()
def state(action: str, slot: int | None = None, version: str | None = None) -> str:
    """Savestates. action: save <slot> | load <slot> | checkpoint | rollback | versions <slot> | restore <slot>.
    checkpoint/rollback keep one state in memory: checkpoint before anything risky, rollback if it went wrong.
    Saving over a slot never loses it: every older version is kept. versions lists them (newest first);
    restore puts one back into the slot (version = a name from versions), then load the slot.
    rewind does not work here: the game only runs in paused steps, which never fill RetroArch's rewind
    buffer."""
    action = action.strip().lower()
    content = game.rom_path.stem
    if action == "rewind":
        return ("rewind isn't available in this setup (frames run while paused never reach RetroArch's rewind"
                " buffer). Use checkpoint before a risky step and rollback after it, or load a saved slot.")
    if action in {"versions", "restore"} and slot is None:
        return f"{action} needs a slot"
    if action == "versions":
        vs = states.versions(slot)
        return "\n".join(p.stem for p in vs) if vs else f"slot {slot} has no older versions"
    if action == "restore":
        if slot in game.protected_slots:
            return f"slot {slot} is protected; restore into another slot's history instead"
        return states.restore(content, slot, version or "")
    if action == "save":
        if slot in game.protected_slots:
            return f"NOT SAVED: slot {slot} is protected (never overwrite it). Pick another slot."
        if slot is not None:
            states.keep(content, slot)
    return ra.state(action, slot)


@mcp.tool()
def ask_local(question: str) -> str:
    """Ask the local vision model (on this Mac, free, ~a few seconds) a question about the current frame,
    e.g. "What does the text box say?" or "Is a menu open, and which item is the cursor on?".
    It can misread; use your own look for anything that matters."""
    path = ra.screenshot()
    img = PILImage.open(path)
    img = img.resize((img.width * 3, img.height * 3), PILImage.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    body = {
        "model": LOCAL_MODEL,
        "stream": False,
        "think": False,
        "messages": [
            {"role": "system", "content": f"You look at one frame of {game.title or 'a video game'} and answer briefly"
                                          " and literally. Say when you are unsure."},
            {"role": "user", "content": question, "images": [base64.b64encode(buf.getvalue()).decode()]},
        ],
    }
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["message"]["content"].strip()


BLOCKED = {"QUIT", "CLOSE_CONTENT", "UNLOAD_CORE", "LOAD_CORE", "LOAD_CONTENT", "WRITE_CORE_MEMORY", "WRITE_CORE_RAM"}


@mcp.tool()
def command(line: str) -> str:
    """Send any RetroArch network command and return its reply (e.g. "GET_STATUS", "HELP PRESS", "WATCH")."""
    word = line.split()[0].upper() if line.split() else ""
    if word in BLOCKED:
        hint = " Memory writes go through write_memory, which is there only when cheats are on." if "WRITE" in word else ""
        return f"{word} is not allowed through this tool.{hint}"
    return ra.cmd(line)


if game.guide and os.environ.get("RETRO_AGENT_GUIDE") == "1":
    @mcp.tool()
    def guide(chapter: int | None = None, find: str | None = None) -> str:
        """Story hints (spoilers), start to the ending: what to do next and where. Use when you are stuck,
        not before every step. No arguments: the chapter list. chapter=N: that chapter and the next.
        find="Magus": every chapter that mentions it."""
        text = game.guide.read_text()
        intro, *rest = text.split("\n## ")
        parts = ["## " + p for p in rest]
        chapters = [p for p in parts if p.startswith("## Chapter")]
        if find:
            hits = [p for p in chapters if find.lower() in p.lower()]
            return "\n".join(hits) if hits else f"No chapter mentions {find!r}. Chapters:\n" + "\n".join(p.splitlines()[0] for p in chapters)
        if chapter is not None:
            i = next((k for k, p in enumerate(chapters) if p.startswith(f"## Chapter {chapter}:") or p.startswith(f"## Chapter {chapter} ")), None)
            if i is None:
                return "No such chapter. Chapters:\n" + "\n".join(p.splitlines()[0] for p in chapters)
            return intro.strip() + "\n\n" + "\n".join(chapters[i:i + 2])
        return (intro.strip() + "\n\nChapters (call guide(chapter=N) to read one; find=\"name\" to search):\n"
                + "\n".join(p.splitlines()[0][3:] for p in chapters))


if cheats.enabled():
    @mcp.tool()
    def write_memory(address: str, hex_bytes: str, reason: str) -> str:
        """CHEAT: write bytes into the game's memory. Cheats are on for this run, and every write is logged
        with its reason; the run will be reported as assisted. hex_bytes: e.g. "ff 03". reason: why."""
        addr = game.memory_offset(address)
        data = bytes.fromhex(hex_bytes.replace(",", " "))
        ra.write(addr, data, reason=reason)
        return f"wrote {len(data)} bytes at {addr:05x} (logged)"

    _named = game.cheats()
    if _named:
        @mcp.tool(description="CHEAT: a named edit from the game adapter, logged like write_memory. Cheats: "
                              + ", ".join(sorted(_named)) + ". arg: what it needs (see each name), reason: why.")
        def cheat(name: str, reason: str, arg: str = "") -> str:
            fn = _named.get(name)
            if not fn:
                return f"no cheat {name!r}; there are: {', '.join(sorted(_named))}"
            return fn(ra, arg, reason)


game.register_tools(mcp, ctx)


if __name__ == "__main__":
    mcp.run()
