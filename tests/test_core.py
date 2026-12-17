"""Offline tests for the generic core: no RetroArch needed. Run: uv run python -m unittest discover tests"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from retro_agent import cheats, states  # noqa: E402
from retro_agent.game import Game, load  # noqa: E402
from retro_agent.retroarch import MAX_FRAMES, RetroArch  # noqa: E402
from retro_agent.scripts import MAX_STEPS, _space_conditions, _split_script  # noqa: E402


class FakeRA(RetroArch):
    """Answers reads with zeros and records every command instead of sending it."""

    def __init__(self):
        self.sent = []

    def cmd(self, line, reply=True, timeout=None):
        self.sent.append(line)
        if line.startswith("READ_CORE_MEMORY"):
            _, addr, n = line.split()
            return f"READ_CORE_MEMORY {addr} " + " ".join(["00"] * int(n))
        return "OK"


class Scripts(unittest.TestCase):
    def test_spacing(self):
        self.assertEqual(_space_conditions("run 5; stop b00==1"), "run 5; stop b00 == 1")
        self.assertEqual(_space_conditions("until 1d==1a"), "until 1d == 0x1a")

    def test_split_respects_limits(self):
        parts = _split_script("run 1000; press 1 a 4; run 900; stop 10 == 1")
        for part in parts:
            frames = sum(int(s.split()[-1]) for s in part if s.startswith(("run", "press")))
            self.assertLessEqual(frames, MAX_FRAMES)
            self.assertLessEqual(len(part), MAX_STEPS)
            self.assertIn("stop 10 == 1", part)     # every part repeats the stops
        total = sum(int(s.split()[-1]) for p in parts for s in p if s.startswith(("run", "press")))
        self.assertEqual(total, 1904)


class Cheats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = mock.patch.object(cheats, "LEDGER", Path(self.tmp.name) / "cheats.jsonl")
        self.ledger.start()

    def tearDown(self):
        self.ledger.stop()
        self.tmp.cleanup()

    def test_write_refused_when_off(self):
        ra = FakeRA()
        with mock.patch.dict(os.environ, {"RETRO_AGENT_CHEATS": "off"}):
            with self.assertRaises(cheats.CheatsOff):
                ra.write(0x10, b"\x01", reason="test")
        self.assertFalse([c for c in ra.sent if c.startswith("WRITE")])
        self.assertEqual(cheats.entries(), [])

    def test_write_logged_when_on(self):
        ra = FakeRA()
        with mock.patch.dict(os.environ, {"RETRO_AGENT_CHEATS": "on", "RETRO_AGENT_ACTOR": "player"}):
            ra.write(0x10, b"\x01\x02", reason="test edit")
        self.assertIn("WRITE_CORE_MEMORY 10 01 02", ra.sent)
        [e] = cheats.entries()
        self.assertEqual((e["by"], e["reason"], e["before"], e["after"]), ("player", "test edit", "00 00", "01 02"))

    def test_named_cheat_goes_through_the_gate(self):
        from games.chrono_trigger import cheats as ct_cheats
        ra = FakeRA()
        with mock.patch.dict(os.environ, {"RETRO_AGENT_CHEATS": "off"}):
            with self.assertRaises(cheats.CheatsOff):
                ct_cheats.add_item(ra, "Tonic 3", "test")


class States(unittest.TestCase):
    def test_keep_versions_restore(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            live = d / "states" / "Core"
            live.mkdir(parents=True)
            slot = live / "Game.state2"
            with mock.patch.object(states, "states_dir", lambda: d / "states"), \
                 mock.patch.object(states, "HISTORY", d / "history"):
                self.assertIsNone(states.keep("Game", 2))       # nothing to keep yet
                slot.write_bytes(b"first")
                os.utime(slot, (1_700_000_000, 1_700_000_000))
                states.keep("Game", 2)
                slot.write_bytes(b"second")
                os.utime(slot, (1_700_000_100, 1_700_000_100))
                states.keep("Game", 2)
                vs = states.versions(2)
                self.assertEqual(len(vs), 2)
                self.assertEqual(vs[-1].read_bytes(), b"first")
                msg = states.restore("Game", 2, vs[-1].stem)
                self.assertIn("now holds", msg)
                self.assertEqual(slot.read_bytes(), b"first")
                self.assertEqual(len(states.versions(2)), 2)    # "second" was already kept


class Adapter(unittest.TestCase):
    def test_load_chrono_trigger(self):
        g = load("chrono_trigger")
        self.assertIsInstance(g, Game)
        self.assertTrue(g.brief.exists())
        self.assertTrue(g.guide and g.guide.exists())
        self.assertEqual(g.memory_offset("$7E2980"), 0x2980)
        self.assertIn(1, g.protected_slots)

    def test_base_game_defaults(self):
        g = Game()
        self.assertEqual(g.read_state(None), {})
        self.assertEqual(g.play_guard(None, "run 5", 4), (None, []))


def server_tools(env: dict) -> set[str]:
    code = ("import asyncio, retro_agent.server as s;"
            "print(' '.join(sorted(t.name for t in asyncio.run(s.mcp.list_tools()))))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, **env},
                         capture_output=True, text=True, check=True)
    return set(out.stdout.split())


class Server(unittest.TestCase):
    CORE = {"look", "press", "wait", "play", "game_state", "read_memory", "state", "ask_local", "command"}
    CT = {"inventory", "room_map", "walk_to", "go_to_exit", "battle_status", "fight", "use_item", "heal",
          "world_map", "go_to_place"}

    def test_default_tools(self):
        tools = server_tools({"RETRO_AGENT_CHEATS": "off", "RETRO_AGENT_GUIDE": "0"})
        self.assertEqual(tools, self.CORE | self.CT)

    def test_guide_and_cheats_are_opt_in(self):
        tools = server_tools({"RETRO_AGENT_CHEATS": "on", "RETRO_AGENT_GUIDE": "1"})
        self.assertEqual(tools, self.CORE | self.CT | {"guide", "write_memory", "cheat"})


class Stats(unittest.TestCase):
    def test_edits_row(self):
        out = subprocess.run([str(ROOT / "bin" / "stats"), "--json"], cwd=ROOT, capture_output=True, text=True)
        if out.returncode:   # no runtime/ in this checkout
            self.skipTest(out.stderr.strip()[-200:])
        self.assertIn("edits", json.loads(out.stdout))


if __name__ == "__main__":
    unittest.main()
