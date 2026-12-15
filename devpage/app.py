"""Local dev page for retro-agent: live game state, room map with routes, frames, sessions, notes.

Read-only: it reads RAM and files and never runs frames or presses buttons, so it can stay open
while an agent plays. Serves on 127.0.0.1 only.
Run: bin/dev  (or: uv run python devpage/app.py [port])
"""
from __future__ import annotations

import json
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ct  # noqa: E402
import nav  # noqa: E402
import world  # noqa: E402
from retroarch import FRAMES, RetroArch, RetroArchError  # noqa: E402

RUNTIME = ROOT / "runtime"
SESSIONS = RUNTIME / "sessions"
STATE_LOG = RUNTIME / "state_log.jsonl"
NOTES = RUNTIME / "notes.md"
PAGE = Path(__file__).resolve().parent / "index.html"
DOCS = ROOT / "docs"
_stats_cache: dict = {"t": 0.0, "data": {}}

_lock = threading.Lock()
_ra: RetroArch | None = None
_room_cache: dict = {"key": None, "t": 0.0, "data": None}


def client() -> RetroArch:
    global _ra
    if _ra is None:
        _ra = RetroArch(timeout=2.0)
    return _ra


# ---- live --------------------------------------------------------------------------------
def _room_payload(ra: RetroArch) -> dict:
    room = nav.Room(ra)
    grid = []
    for y in range(min(room.h, 64)):
        row = []
        for x in range(min(room.w, 64)):
            if y in room.chest_rows and not room.treasure[(y << 8) | x] & 0x80:
                c = "$"
            elif room.is_stair(x, y):
                c = "/"
            elif room.shape_at(x, y) in (0x18, 0x19):
                c = "="
            elif room.shape_at(x, y) >= 0x1E:
                c = "H"  # ladders and chains
            else:
                c = "." if any(room.step_onto(x, y, p) >= 0 for p in (1, 2, room.plane)) else "#"
            row.append(c)
        grid.append("".join(row))
    exits = []
    for i, e in enumerate(nav.exits(room.loc)):
        clear = room.route(set(e.tiles))
        path = clear or room.route(set(e.tiles), avoid_people=False)
        exits.append({
            "i": i, "dest": e.dest_name, "tiles": e.tiles,
            "route": nav.describe(nav.legs(room.tile, path)) if path else None,
            "path": [list(room.tile)] + [[x, y] for x, y, _ in path] if path else [],
            "through_people": bool(path and not clear),
        })
    return {"loc": room.loc, "w": min(room.w, 64), "h": min(room.h, 64), "tile": list(room.tile),
            "plane": room.plane, "grid": grid, "people": sorted(list(t) for t in room.people),
            "exits": exits}


def _world_payload(ra: RetroArch) -> dict:
    w = world.World(ra)
    rows = ["".join("." if w.free(x, y) else "#" for x in range(world.COLS)) for y in range(world.ROWS)]
    places = []
    for i, p in enumerate(w.places[:24]):
        path = w.route(p) if i < 8 else None
        places.append({"i": i, "name": p.name, "cells16": p.cells16, "dist": p.dist,
                       "route": world.describe(world.legs(w.cell, path)) if path is not None else None,
                       "path": [list(w.cell)] + [list(c) for c in path] if path else []})
    return {"cols": world.COLS, "rows": world.ROWS, "grid": rows, "cell": list(w.cell), "places": places}


def live() -> dict:
    with _lock:
        ra = client()
        try:
            status = ra.status()
        except (RetroArchError, OSError) as e:
            return {"online": False, "error": str(e)}
        try:
            st = ct.read_state(ra)
        except Exception as e:  # mid-transition reads can fail; report, don't crash
            return {"online": True, "status": status, "error": f"state: {e}"}
        world_map = world.is_world(st["location_id"])
        room = wmap = None
        if world_map:
            key = ("world", st["location_id"], int.from_bytes(ra.read(world.POS_X, 4), "little"))
            now = time.time()
            if _room_cache["key"] != key or now - _room_cache["t"] > 5:
                try:
                    _room_cache.update(key=key, t=now, data=_world_payload(ra))
                except Exception as e:
                    _room_cache.update(key=None, data={"error": str(e)})
            wmap = _room_cache["data"]
        elif st["control"] and not st["in_battle"]:
            key = (st["location_id"], tuple(st["tile"]))
            now = time.time()
            if _room_cache["key"] != key or now - _room_cache["t"] > 3:
                try:
                    _room_cache.update(key=key, t=now, data=_room_payload(ra))
                except Exception as e:
                    _room_cache.update(key=None, data={"error": str(e)})
            room = _room_cache["data"]
        st.pop("raw", None)
        return {"online": True, "status": status, "state": st, "summary": ct.summary(st),
                "world_map": world_map, "room": room, "world": wmap, "t": time.time()}


# ---- frames ------------------------------------------------------------------------------
LIVE = RUNTIME / "dev" / "live.png"


def capture() -> dict:
    """A fresh frame into runtime/dev/live.png, only while no agent session is running (the agent's
    screenshots share RetroArch's screenshot folder, so two takers at once could swap files)."""
    if any(s["running"] for s in sessions()):
        return {"ok": False, "reason": "agent playing: showing its frames"}
    with _lock:
        try:
            client().screenshot(wait=3.0, dest=LIVE)
        except (RetroArchError, OSError) as e:
            return {"ok": False, "reason": str(e)}
    return {"ok": True, "t": LIVE.stat().st_mtime}


def frames(n: int = 48) -> dict:
    nums = sorted(int(p.stem) for p in FRAMES.glob("[0-9]*.png"))
    latest = nums[-1] if nums else 0
    mtime = (FRAMES / f"{latest:06d}.png").stat().st_mtime if nums else None
    return {"latest": latest, "latest_mtime": mtime, "recent": nums[-n:]}


# ---- sessions ----------------------------------------------------------------------------
def _session_start(path: Path) -> float:
    return datetime.strptime(path.stem, "%Y%m%d-%H%M%S").timestamp()


def _parse_session(path: Path, events: bool = False) -> dict:
    tools: dict[str, int] = {}
    out = {"id": path.stem, "start": _session_start(path), "end": path.stat().st_mtime,
           "model": None, "guide": False, "turns": None, "cost": None, "result": None,
           "running": False, "tools": tools, "events": []}
    done = False
    for line in path.read_text().splitlines():
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = m.get("type")
        if kind == "system" and m.get("subtype") == "init":
            out["model"] = m.get("model")
            out["guide"] = any(t.endswith("__guide") for t in m.get("tools", []))
        elif kind == "assistant":
            for c in m["message"].get("content", []):
                if c.get("type") == "tool_use":
                    name = c["name"].replace("mcp__retroarch__", "")
                    tools[name] = tools.get(name, 0) + 1
                    if events:
                        out["events"].append({"kind": "tool", "name": name, "input": json.dumps(c.get("input", {}))[:300]})
                elif c.get("type") == "text" and c["text"].strip() and events:
                    out["events"].append({"kind": "say", "text": c["text"].strip()[:600]})
        elif kind == "user" and events and isinstance(m.get("message", {}).get("content"), list):
            for c in m["message"]["content"]:
                if c.get("type") == "tool_result":
                    content = c.get("content")
                    text = content if isinstance(content, str) else " ".join(
                        x.get("text", "") for x in content or [] if x.get("type") == "text")
                    has_image = not isinstance(content, str) and any(x.get("type") == "image" for x in content or [])
                    out["events"].append({"kind": "error" if c.get("is_error") else "result",
                                          "text": text[:400], "image": has_image})
        elif kind == "result":
            done = True
            out["turns"], out["cost"] = m.get("num_turns"), m.get("total_cost_usd")
            out["result"] = m.get("result")
            if m.get("duration_ms"):
                out["end"] = out["start"] + m["duration_ms"] / 1000
    out["running"] = not done and time.time() - path.stat().st_mtime < 180
    # frames seen during the session, from the state log
    seen = [r["next_frame"] for r in _state_log() if out["start"] <= r["t"] <= out["end"] + 5]
    out["frames"] = [min(seen), max(seen)] if seen else None
    if not events:
        out.pop("events")
    return out


def sessions() -> list[dict]:
    return [_parse_session(p) for p in sorted(SESSIONS.glob("*.jsonl"))]


def session(sid: str) -> dict | None:
    p = SESSIONS / f"{sid}.jsonl"
    return _parse_session(p, events=True) if p.exists() and p.parent == SESSIONS else None


# ---- progress ----------------------------------------------------------------------------
_log_cache: dict = {"mtime": None, "rows": []}


def _state_log() -> list[dict]:
    if not STATE_LOG.exists():
        return []
    mtime = STATE_LOG.stat().st_mtime
    if _log_cache["mtime"] != mtime:
        rows = []
        for line in STATE_LOG.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        _log_cache.update(mtime=mtime, rows=rows)
    return _log_cache["rows"]


def progress() -> list[dict]:
    """One point per state read: time, story counter, location, battle, party HP fraction."""
    out = []
    for r in _state_log():
        party = r.get("party") or []
        hp = sum(p.get("battle_hp", p["hp"]) if r.get("in_battle") else p["hp"] for p in party)
        mx = sum(p["max_hp"] for p in party) or 1
        out.append({"t": r["t"], "frame": r.get("next_frame"), "story": r.get("story"),
                    "location": r.get("location"), "battle": bool(r.get("in_battle")), "hp": round(hp / mx, 3)})
    return out


def report() -> dict:
    """The report preview's text: the final report once written, then the playthrough journal."""
    parts = [(DOCS / n).read_text() for n in ("REPORT.md", "PLAYTHROUGH.md") if (DOCS / n).exists()]
    return {"markdown": "\n\n".join(parts)}


def stats() -> dict:
    """bin/stats --json, cached for 30 s (it reads every session log)."""
    import subprocess
    if time.time() - _stats_cache["t"] > 30:
        r = subprocess.run([sys.executable, "-I", str(ROOT / "bin" / "stats"), "--json"], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return {"error": f"bin/stats failed: {r.stderr[-400:]}"}
        _stats_cache.update(t=time.time(), data=json.loads(r.stdout))
    return {**_stats_cache["data"], "age": round(time.time() - _stats_cache["t"])}


# ---- http --------------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # quiet
        pass

    def _send(self, body: bytes, ctype: str, code: int = 200, cache: str = "no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(json.dumps(obj).encode(), "application/json", code)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path in ("/", "/index.html"):
                return self._send(PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/live":
                return self._json(live())
            if url.path == "/api/frames":
                return self._json(frames(int(q.get("n", ["48"])[0])))
            if url.path == "/api/capture":
                return self._json(capture())
            if url.path == "/live.png":
                return self._send(LIVE.read_bytes(), "image/png") if LIVE.exists() else self._json({"error": "none"}, 404)
            if url.path.startswith("/frames/"):
                name = Path(url.path).name
                p = FRAMES / name
                if name.endswith(".png") and name[:-4].isdigit() and p.exists():
                    return self._send(p.read_bytes(), "image/png", cache="max-age=86400")
                return self._json({"error": "no such frame"}, 404)
            if url.path == "/api/sessions":
                return self._json(sessions())
            if url.path.startswith("/api/session/"):
                s = session(url.path.rsplit("/", 1)[1])
                return self._json(s) if s else self._json({"error": "no such session"}, 404)
            if url.path == "/api/progress":
                return self._json(progress())
            if url.path == "/api/report":
                return self._json(report())
            if url.path == "/api/stats":
                return self._json(stats())
            if url.path == "/api/notes":
                return self._json({"text": NOTES.read_text() if NOTES.exists() else ""})
            return self._json({"error": "not found"}, 404)
        except Exception as e:  # keep the page alive; show the error
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 3241
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"retro-agent dev page: http://127.0.0.1:{port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
