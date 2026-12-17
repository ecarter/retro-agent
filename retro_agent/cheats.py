"""Cheat policy: memory writes are off unless asked for, and every one that happens is logged.

RETRO_AGENT_CHEATS=on turns them on for whoever runs with it: the player (bin/agent --cheats) or a
developer script. With it unset every write is refused, so a run can't be edited by accident. Each
write that goes through is a line in runtime/cheats.jsonl (when, who, what changed, why), and
bin/stats reports the run as clean or assisted from that file.

RETRO_AGENT_ACTOR names who is writing: the MCP server sets "player"; anything else is "developer".
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "runtime" / "cheats.jsonl"


class CheatsOff(PermissionError):
    pass


def enabled() -> bool:
    return os.environ.get("RETRO_AGENT_CHEATS", "off").strip().lower() in {"on", "1", "true", "yes"}


def require(what: str) -> None:
    if not enabled():
        raise CheatsOff(f"cheats are off, so {what} is refused. Set RETRO_AGENT_CHEATS=on (bin/agent --cheats for"
                        " the player) to allow it; every edit is then logged and the run is reported as assisted.")


def record(kind: str, detail: dict, reason: str = "", by: str | None = None) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = {"t": time.time(), "kind": kind, "by": by or os.environ.get("RETRO_AGENT_ACTOR", "developer"),
             "reason": reason, **detail}
    with LEDGER.open("a") as f:
        f.write(json.dumps(entry) + "\n")


def entries() -> list[dict]:
    if not LEDGER.exists():
        return []
    out = []
    for line in LEDGER.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out
