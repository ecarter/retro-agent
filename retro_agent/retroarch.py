"""Client for RetroArch's UDP network command interface (nightly build).

Commands that answer are sent and their reply returned. SCREENSHOT does
not answer: it writes a PNG, so screenshot() waits for the new file.
Most stepping commands finish paused, so the game waits while the agent thinks.
"""
from __future__ import annotations

import re
import socket
import time
from pathlib import Path

from retro_agent import cheats

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "runtime" / "retroarch.cfg"
SHOTS = ROOT / "runtime" / "screenshots"
FRAMES = ROOT / "runtime" / "frames"

BUTTONS = {"a", "b", "x", "y", "l", "r", "start", "select", "up", "down", "left", "right"}
MAX_FRAMES = 540  # RetroArch runs at most nine seconds of frames per request
READ_CHUNK = 1024  # bytes per READ_CORE_MEMORY: the UDP reply buffer is 4096 chars, 3 per byte


class RetroArchError(RuntimeError):
    pass


def _cfg(key: str, default: str) -> str:
    m = re.search(rf'^{key}\s*=\s*"([^"]*)"', CFG.read_text(), re.M) if CFG.exists() else None
    return m.group(1) if m and m.group(1) else default


class RetroArch:
    def __init__(self, host: str = "127.0.0.1", port: int | None = None, timeout: float = 15.0):
        self.addr = (host, port or int(_cfg("network_cmd_port", "55355")))
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(timeout)

    # -- transport ---------------------------------------------------------
    def _drain(self) -> None:
        """Drop late replies left over from an earlier timed-out request."""
        self.sock.setblocking(False)
        try:
            while True:
                self.sock.recvfrom(65535)
        except (BlockingIOError, OSError):
            pass
        finally:
            self.sock.setblocking(True)
            self.sock.settimeout(self.sock.gettimeout() or 15.0)

    def cmd(self, line: str, reply: bool = True, timeout: float | None = None) -> str:
        self._drain()
        self.sock.sendto(line.encode(), self.addr)
        if not reply:
            return ""
        if timeout:
            self.sock.settimeout(timeout)
        try:
            data, _ = self.sock.recvfrom(65535)
        except socket.timeout as e:
            raise RetroArchError(f"no reply to {line.split()[0]} (is the nightly running with network_cmd_enable?)") from e
        text = data.decode(errors="replace").strip()
        if " ERROR " in f" {text} " or text.startswith("-1"):
            raise RetroArchError(text)
        return text

    # -- status ------------------------------------------------------------
    def status(self) -> str:
        return self.cmd("GET_STATUS")

    # -- time and input ----------------------------------------------------
    @staticmethod
    def _buttons(buttons: str) -> str:
        parts = [b.strip().lower() for b in re.split(r"[+ ,]+", buttons) if b.strip()]
        bad = [b for b in parts if b not in BUTTONS]
        if not parts or bad:
            raise ValueError(f"unknown buttons {bad or buttons!r}; use {sorted(BUTTONS)}")
        return "+".join(parts)

    def run(self, frames: int) -> str:
        out = []
        while frames > 0:
            n = min(frames, MAX_FRAMES)
            out.append(self.cmd(f"RUN_FRAMES {n}", timeout=n / 60 + 10))
            frames -= n
        return out[-1] if out else ""

    def press(self, buttons: str, frames: int = 4, player: int = 1) -> str:
        frames = max(1, min(frames, MAX_FRAMES))
        return self.cmd(f"PRESS {player} {self._buttons(buttons)} {frames}", timeout=frames / 60 + 10)

    def steps(self, script: str) -> str:
        """STEPS: e.g. 'press 1 a 4; run 30; until 0x1d == 0'. At most 32 steps."""
        return self.cmd(f"STEPS {script}", timeout=MAX_FRAMES / 60 + 15)

    def run_until(self, condition: str, max_frames: int = MAX_FRAMES) -> str:
        return self.cmd(f"RUN_UNTIL {condition} {max_frames}", timeout=max_frames / 60 + 10)

    def watch(self, **labels: int | None) -> str:
        """watch(hp=0x5E30, off_label=None). Values come back with every step."""
        args = " ".join(f"{k} {'off' if v is None else format(v, 'x')}" for k, v in labels.items())
        return self.cmd(f"WATCH {args}".strip())

    # -- memory ------------------------------------------------------------
    def read(self, address: int, length: int) -> bytes:
        """Read WRAM; address is the 0-based offset (SNES $7E0000 -> 0)."""
        data = bytearray()
        while length > 0:
            n = min(length, READ_CHUNK)
            reply = self.cmd(f"READ_CORE_MEMORY {address:x} {n}")
            # "READ_CORE_MEMORY <addr> <hex bytes...>"
            hexes = reply.split()[2:]
            data += bytes(int(h, 16) for h in hexes)
            address += n
            length -= n
        return bytes(data)

    def write(self, address: int, values: bytes, reason: str = "", by: str | None = None) -> str:
        """Write memory: a cheat. Refused unless cheats are on (RETRO_AGENT_CHEATS=on); every write that
        goes through is logged in runtime/cheats.jsonl, so a run can always say whether it was clean."""
        cheats.require("write memory")
        before = self.read(address, len(values))
        out = self.cmd(f"WRITE_CORE_MEMORY {address:x} " + " ".join(f"{b:02x}" for b in values))
        cheats.record("write", {"address": f"{address:x}", "before": before.hex(" "), "after": bytes(values).hex(" ")},
                      reason, by)
        return out

    # -- states ------------------------------------------------------------
    def state(self, action: str, arg: int | None = None) -> str:
        if action not in {"save", "load", "checkpoint", "rollback", "rewind"}:
            raise ValueError("action is save, load, checkpoint, rollback or rewind")
        return self.cmd(f"STATE {action}" + (f" {arg}" if arg is not None else ""), timeout=20)

    # -- frames ------------------------------------------------------------
    def screenshot(self, wait: float = 5.0, dest: Path | None = None) -> Path:
        """Take a frame; returns runtime/frames/NNNNNN.png.

        RetroArch names screenshots by the second, so two in one second would
        share a name: each one is moved out of the folder as soon as it lands.
        """
        SHOTS.mkdir(parents=True, exist_ok=True)
        FRAMES.mkdir(parents=True, exist_ok=True)
        for old in SHOTS.glob("*.png"):
            old.unlink()
        self.cmd("SCREENSHOT", reply=False)
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            new = list(SHOTS.glob("*.png"))
            if new:
                path = new[0]
                # wait until the write is done: a PNG ends with its IEND chunk. A size that held still for
                # 50 ms once let a file that was still being written through (session 95).
                while time.monotonic() < deadline:
                    with path.open("rb") as f:
                        f.seek(0, 2)
                        if f.tell() >= 12:
                            f.seek(-12, 2)
                            if f.read(12) == b"\x00\x00\x00\x00IEND\xaeB`\x82":
                                break
                    time.sleep(0.03)
                else:
                    raise RetroArchError(f"SCREENSHOT {path.name} was still being written after {wait:.0f} s")
                if dest:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    return path.replace(dest)
                n = 1 + max((int(p.stem) for p in FRAMES.glob("[0-9]*.png")), default=0)
                return path.rename(FRAMES / f"{n:06d}.png")
            time.sleep(0.05)
        raise RetroArchError("SCREENSHOT wrote no file (is content running?)")
