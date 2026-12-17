"""MCP server: RetroArch (nightly, UDP commands) as tools for Claude.

Run by Claude Code over stdio (see .mcp.json). The game stays paused between
calls, so thinking time costs nothing in the game.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image
from PIL import Image as PILImage

import ct
import battle
import menu
import nav
import world
from retroarch import MAX_FRAMES, RetroArch

mcp = FastMCP("retroarch")

# One game, one controller: players send several calls in one message (session 120 queued three `fight`
# calls at once), so every tool takes this lock and calls never interleave their button presses.
import functools
import threading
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
    if st["in_battle"]:
        try:
            return ct.summary(st, battle_detail=False) + "\n" + battle.describe(battle.read(ra))
        except Exception:
            pass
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
def press(buttons: str, frames: int = 4, wait: int = 20, look: bool = True, confirm_choice: bool = False):
    """Press buttons together for some frames, let go, then run `wait` more frames (up to 3600); the game
    pauses after.

    buttons: one or more of a b x y l r start select up down left right, joined by "+" (e.g. "right+b").
    60 frames is one second. Walking one tile in Chrono Trigger takes about 16 frames held.
    While a dialogue choice box is open, `a` picks the highlighted option and can't be undone, so it is
    only pressed with confirm_choice=True (two quick `a` presses once answered Magus's question, session 91).
    """
    if "a" in buttons.split("+") and not confirm_choice and ra.read(ct.CHOICE, 1)[0] == 2:
        row = ra.read(ct.CHOICE_ROW, 1)[0]
        return _with_frame(f"NOT PRESSED: a choice box is open with the cursor on option {row}. Move with up/down,"
                           " then press a with confirm_choice=True to pick it.", look)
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


@mcp.tool()
def play(script: str, look: bool = True):
    """Run a STEPS script, steps separated by ";", then pause. RetroArch runs at most 540 frames (9
    seconds) and 32 steps a request, so a longer script is sent as several requests, cut between steps
    (a long run or press is cut in two); its stop conditions apply to every part, and the script ends
    at the first part that stops. Steps:
    "run <frames>", "press 1 <buttons> <frames>", "until <addr> <op> <value>" (op: == != < > <= >=,
    addr is a hex WRAM offset; the value is decimal unless written 0x.., and a bare value with hex letters
    such as 1a is read as hex), "checkpoint", and up to four "stop <condition>" that end it early.
    Example: "press 1 down 16; press 1 down 16; press 1 a 4; run 30".
    Unless the script presses x itself, it also stops when a naming screen, shop, menu or battle opens,
    so that queued `a` presses don't type letters into a name, buy things or pick battle commands.
    """
    script = _space_conditions(script)
    stops = [s for s in script.split(";") if s.strip().startswith("stop")]
    opens_menu = any(re.match(r"press\s+\d+\s+(\S*\+)?x(\+|\s)", s.strip()) for s in script.split(";"))
    presses_a = any(re.match(r"press\s+\d+\s+(\S*\+)?a(\+|\s)", st.strip()) for st in script.split(";"))
    if presses_a:
        # a script started while a naming screen, shop or choice box is already up sends its `a` presses
        # straight into it: two scripts sent together typed "AAgus" on Magus's naming screen (session 91)
        bm, inb, menu_ = ra.read(ct.BATTLE_MENU, 1)[0], ra.read(ct.IN_BATTLE, 1)[0] & 1, ra.read(ct.MENU, 2)
        loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
        # the world map also reads $95D5 != 0x80 (a flying-Epoch script was refused, session 98)
        special = bm != 0x80 and not inb and menu_ != b"\x01\x06" and not 0x1F0 <= loc <= 0x1F7
        if special or ra.read(ct.CHOICE, 1)[0] == 2:
            what = "a choice box" if not special else "a naming screen, shop or menu"
            return _with_frame(f"NOT RUN: {what} is open, and this script's `a` presses would go straight into it."
                               " Use press for single, deliberate presses there (confirm_choice=True on a choice box;"
                               " start accepts a name).", look)
    guard = len(stops) < 4 and not opens_menu and ra.read(ct.BATTLE_MENU, 1)[0] == 0x80
    # a choice box opening mid-script would take the next queued `a` as its answer (session 91)
    choice_guard = len(stops) + guard < 4 and ra.read(ct.CHOICE, 1)[0] != 2
    parts = _split_script(script)
    reply = ""
    ran = 0
    for i, part in enumerate(parts):
        if guard:
            part = part + [f"stop becomes {ct.BATTLE_MENU:x} != 128"]
        if choice_guard:
            part = part + [f"stop becomes {ct.CHOICE:x} == 2"]
        reply = ra.steps("; ".join(part))
        hit = re.search(r"^STOP (\d+)", reply, re.M)   # which stop step ended it ("STOP 2" has its own line)
        hit = int(hit.group(1)) if hit else 0
        m = re.match(r"\w+ (\d+)", reply)
        ran += int(m.group(1)) if m else 0
        if guard and reply.startswith("STOPPED") and hit == len(stops) + 1:
            reply += ("\nStopped early: a naming screen, shop, menu or battle opened, and the rest of the script was"
                      " skipped. On a naming screen press start to accept the name; in a battle use fight.")
        if choice_guard and reply.startswith("STOPPED") and hit == len(stops) + guard + 1:
            row = ra.read(ct.CHOICE_ROW, 1)[0]
            reply += (f"\nStopped early: a choice box opened (cursor on option {row}) and the rest of the script was"
                      " skipped, so no queued press answered it. Move with up/down, then press a with confirm_choice=True.")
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
    """Read the game's memory: mode (field, dialogue, menu, battle, cutscene), location, tile, party HP/MP/level,
    gold, story counter, and in battle the enemies. Every press/wait/play reply already includes this."""
    return _state_text()


@mcp.tool()
def inventory() -> str:
    """The item bag: name x count."""
    return "\n".join(f"{n} x{c}" for n, c in ct.inventory(ra)) or "empty"


def _exit_lines(room: nav.Room) -> list[str]:
    lines = []
    for i, e in enumerate(nav.exits(room.loc)):
        span = f"({e.x},{e.y})" if e.length == 1 else f"({e.x},{e.y})-({e.tiles[-1][0]},{e.tiles[-1][1]})"
        clear = room.route(set(e.tiles))
        path = clear or room.route(set(e.tiles), avoid_people=False)
        how = nav.describe(nav.legs(room.tile, path)) if path else "no walkable route from here"
        if path and not clear:
            how += " (people stand in the way)"
        lines.append(f"exit {i}: to {e.dest_name} at {span}: {how}")
    return lines


@mcp.tool()
def room_map(full: bool = False) -> str:
    """The current room as a grid from the game's own collision data, with its exits and a walking
    route to each. '@' you, '.' floor, '#' wall, '/' stairs, '=' half wall, '$' chest,
    'P' a person blocks this tile, digits = exit tiles. x runs right, y runs down. Field rooms only.
    Shows 24 tiles either side of you and 14 above and below; full=True shows the whole room."""
    loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
    if world.is_world(loc):
        return "This is the world map, which has no room grid: use world_map and go_to_place.\n\n" + world.summary(world.World(ra))
    if not nav.settle(ra, 60):
        return "No room map: the player does not have control right now (cutscene, dialogue, menu or room change)."
    room = nav.Room(ra)

    marks = {t: str(i % 10) for i, e in enumerate(nav.exits(room.loc)) for t in e.tiles}
    name = ct._names("locations").get(room.loc, hex(room.loc))
    return "\n".join([f"{name} ({room.loc:#05x}), {room.w}x{room.h} tiles, you are at {room.tile}",
                      *_exit_lines(room), nav.ascii_map(room, marks, None if full else (24, 14))])


@mcp.tool()
def walk_to(x: int, y: int, look: bool = True):
    """Walk to tile (x, y) of the current room along a route found in the game's collision data,
    going around walls and people. Stops early if a text box opens or the room changes."""
    ok, log = nav.walk(ra, {(x, y)})
    return _with_frame(("arrived" if ok else "did not arrive") + "\n" + "\n".join(log), look)


@mcp.tool()
def go_to_exit(destination: str, look: bool = True):
    """Walk out of the current room through the exit to `destination` (a name from room_map, e.g.
    "Telepod Exhibit", or the exit number), through the door and into the next room."""
    if not nav.settle(ra, 60):
        return "The player does not have control right now; try again after the cutscene or text."
    room = nav.Room(ra)
    ex = nav.exits(room.loc)
    pick = None
    if destination.strip().isdigit() and int(destination) < len(ex):
        pick = ex[int(destination)]
    else:
        want = destination.lower().strip()
        matches = [e for e in ex if want in e.dest_name.lower()]
        if matches:
            pick = min(matches, key=lambda e: len(room.route(set(e.tiles)) or range(999)))
    if not pick:
        return "No such exit here. Exits:\n" + "\n".join(_exit_lines(room))
    ok, log = nav.walk(ra, set(pick.tiles), push="auto")
    return _with_frame(("arrived" if ok else "did not arrive") + "\n" + "\n".join(log), look)


@mcp.tool()
def battle_status() -> str:
    """In a fight: whose turn it is, each member's HP, MP and techs (with MP cost), the enemies numbered
    for targeting with their HP, and the battle's items."""
    return battle.describe(battle.read(ra))


@mcp.tool()
def fight(action: str, choice: str | None = None, target: str | None = None, who: str | None = None,
          look: bool = True):
    """Take the next party member's turn in a fight, through the game's own menus, then run until the
    next turn or the end of the fight. action: "attack", "tech" or "item". choice: the tech or item
    name (e.g. "Cyclone", "Tonic"). target: an enemy number from battle_status, a party member's
    name (for healing), or leave it empty for the game's default. who: the member this turn is for;
    if someone else's menu opens, nothing is done (use it when you send several fight calls at once,
    since the turn order can change). Waits for a command menu first."""
    ok, log = battle.take_turn(ra, action, choice, target, who)
    return _with_frame(("done" if ok else "not done") + ": " + "; ".join(log), look)


@mcp.tool()
def use_item(item: str, who: str, look: bool = True):
    """Use an item from the bag on a party member, outside battle, through the field menu (Item, Use/Move,
    the item, the member), e.g. use_item("Elixir", "Marle"). Checked by the item's count dropping.
    In a fight use fight("item", ...) instead."""
    ok, log = menu.use_item(ra, item, who)
    return _with_frame(("done" if ok else "not done") + ": " + "; ".join(log), look)


@mcp.tool()
def heal(who: str | None = None, look: bool = True):
    """Out of battle: heal the party with a healing tech (e.g. Frog's Slurp) through the field menu,
    most hurt first, until everyone is above 90% HP or the healer runs out of MP. who: only heal this
    member (e.g. "Crono"). Use it after fights and before a boss. In a fight, use fight("tech", ...)."""
    ok, log = menu.heal(ra, who)
    return _with_frame(("done" if ok else "not done") + ": " + "; ".join(log), look)


@mcp.tool()
def world_map() -> str:
    """On the world map: the places on it (towns, forests, buildings) nearest first, each with a walking
    route from the game's own map data, in steps of 8 pixels. Places with no walkable route may need
    another way (a bridge, a boat, the story)."""
    loc = int.from_bytes(ra.read(ct.LOCATION, 2), "little") & 0x1FF
    if not world.is_world(loc):
        return "You are not on the world map; use room_map here."
    return world.summary(world.World(ra), n=20)


@mcp.tool()
def go_to_place(place: str, look: bool = True):
    """On the world map: walk to a place by name (e.g. "Guardia Forest", "Truce Market") and press a to
    enter it. Stops early if a text box opens."""
    ok, log = world.go_to_place(ra, place)
    return _with_frame(("arrived" if ok else "did not arrive") + "\n" + "\n".join(log), look)


if os.environ.get("RETRO_AGENT_GUIDE") == "1":
    @mcp.tool()
    def guide(chapter: int | None = None, find: str | None = None) -> str:
        """Story hints (spoilers), start to the ending: what to do next and where. Use when you are stuck,
        not before every step. No arguments: the chapter list. chapter=N: that chapter and the next.
        find="Magus": every chapter that mentions it."""
        text = (Path(__file__).resolve().parent / "agent" / "GUIDE.md").read_text()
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
    checkpoint/rollback keep one state in memory: checkpoint before anything risky, rollback if it went wrong.
    rewind does not work here: the game only runs in paused steps, which never fill RetroArch's rewind
    buffer (checked live 2026-12-16: "rewind 3 seconds" was accepted and nothing moved back)."""
    if action.strip().lower() == "rewind":
        return ("rewind isn't available in this setup (frames run while paused never reach RetroArch's rewind"
                " buffer). Use checkpoint before a risky step and rollback after it, or load a saved slot.")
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
