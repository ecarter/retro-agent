"""MCP server: RetroArch (nightly, UDP commands) as tools for Claude.

Run by Claude Code over stdio (see .mcp.json). The game stays paused between
calls, so thinking time costs nothing in the game.
"""
from __future__ import annotations

import base64
import io
import json
import os
import time
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image
from PIL import Image as PILImage

import ct
from retroarch import MAX_FRAMES, RetroArch

mcp = FastMCP("retroarch")
ra = RetroArch()

OLLAMA = os.environ.get("RETRO_AGENT_OLLAMA", "http://127.0.0.1:11434")
LOCAL_MODEL = os.environ.get("RETRO_AGENT_LOCAL_MODEL", "qwen3.6:35b-a3b")


def _frame(scale: int = 2) -> Image:
    path = ra.screenshot()
    img = PILImage.open(path)
    if scale > 1:
        img = img.resize((img.width * scale, img.height * scale), PILImage.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Image(data=buf.getvalue(), format="png")


def wram_offset(address: str) -> int:
    """'$7E2980', '7E2980', '0x2980' or '2980' -> 0x2980; '$7F0010' -> 0x10010."""
    v = int(address.strip().lower().lstrip("$").removeprefix("0x"), 16)
    if 0x7E0000 <= v <= 0x7FFFFF:
        v -= 0x7E0000
    if not 0 <= v < 0x20000:
        raise ValueError(f"{address} is outside the 128 KB of work RAM")
    return v


STATE_LOG = Path(__file__).resolve().parent / "runtime" / "state_log.jsonl"


def _state_text() -> str:
    try:
        st = ct.read_state(ra)
    except Exception as e:  # a bad read must not hide the frame
        return f"(game state unavailable: {e})"
    # logged with the next frame's number so battle fields can be checked against frames later
    with STATE_LOG.open("a") as f:
        f.write(json.dumps({"t": time.time(), "next_frame": _next_frame_number(), **st}) + "\n")
    return ct.summary(st)


def _next_frame_number() -> int:
    from retroarch import FRAMES
    return 1 + max((int(p.stem) for p in FRAMES.glob("[0-9]*.png")), default=0)


def _with_frame(text: str, look: bool, scale: int = 2):
    text = f"{text}\n{_state_text()}"
    return [text, _frame(scale)] if look else text


@mcp.tool()
def look(scale: int = 2):
    """See the game screen now (a fresh frame, scaled up) and RetroArch's status. Does not advance time."""
    return [f"{ra.status()}\n{_state_text()}", _frame(scale)]


@mcp.tool()
def press(buttons: str, frames: int = 4, wait: int = 20, look: bool = True):
    """Press buttons together for some frames, let go, then run `wait` more frames; the game pauses after.

    buttons: one or more of a b x y l r start select up down left right, joined by "+" (e.g. "right+b").
    60 frames is one second. Walking one tile in Chrono Trigger takes about 16 frames held.
    """
    frames = max(1, min(frames, MAX_FRAMES))
    wait = max(0, min(wait, MAX_FRAMES))
    script = f"press 1 {ra._buttons(buttons)} {frames}" + (f"; run {wait}" if wait else "")
    return _with_frame(ra.steps(script), look)


@mcp.tool()
def wait(frames: int = 60, look: bool = True):
    """Let the game run with no input for some frames (60 = 1 second, up to 3600), then pause."""
    return _with_frame(ra.run(max(1, min(frames, 3600))), look)


@mcp.tool()
def play(script: str, look: bool = True):
    """Run a STEPS script in one request, up to 32 steps separated by ";", then pause. Steps:
    "run <frames>", "press 1 <buttons> <frames>", "until <addr> <op> <value>" (op: == != < > <= >=,
    addr is a hex WRAM offset), "checkpoint", and up to four "stop <condition>" that end it early.
    Example: "press 1 down 16; press 1 down 16; press 1 a 4; run 30".
    """
    return _with_frame(ra.steps(script), look)


@mcp.tool()
def game_state() -> str:
    """Read the game's memory: mode (field, dialogue, menu, battle, cutscene), location, tile, party HP/MP/level,
    gold, story counter, and in battle the enemies. Every press/wait/play reply already includes this."""
    return _state_text()


@mcp.tool()
def inventory() -> str:
    """The item bag: name x count."""
    return "\n".join(f"{n} x{c}" for n, c in ct.inventory(ra)) or "empty"


@mcp.tool()
def read_memory(address: str, length: int = 16) -> str:
    """Read SNES work RAM. address: hex offset into WRAM ($7E0000 = 0, $7F0000 = 10000). Returns a hex dump."""
    addr = wram_offset(address)
    data = ra.read(addr, max(1, min(length, 4096)))
    lines = [f"{addr + i:05x}: " + data[i:i + 16].hex(" ") for i in range(0, len(data), 16)]
    return "\n".join(lines)


@mcp.tool()
def state(action: str, slot: int | None = None) -> str:
    """Savestates. action: save <slot> | load <slot> | checkpoint | rollback | rewind <seconds>.
    checkpoint/rollback keep one state in memory: checkpoint before anything risky, rollback if it went wrong."""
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
            {"role": "system", "content": "You look at one frame of a Super Nintendo game and answer briefly and literally. Say when you are unsure."},
            {"role": "user", "content": question, "images": [base64.b64encode(buf.getvalue()).decode()]},
        ],
    }
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["message"]["content"].strip()


@mcp.tool()
def command(line: str) -> str:
    """Send any RetroArch network command and return its reply (e.g. "GET_STATUS", "HELP PRESS", "WATCH")."""
    if line.split()[0].upper() in {"QUIT", "CLOSE_CONTENT", "UNLOAD_CORE", "LOAD_CORE", "LOAD_CONTENT", "WRITE_CORE_MEMORY", "WRITE_CORE_RAM"}:
        return f"{line.split()[0]} is not allowed through this tool."
    return ra.cmd(line)


if __name__ == "__main__":
    mcp.run()
