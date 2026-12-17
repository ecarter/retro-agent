# SPDX-License-Identifier: GPL-3.0-only
"""Chrono Trigger's own tools: items, room and world-map navigation, battles and the field menu."""
from __future__ import annotations

from . import battle, ct, menu, nav, world


def register(mcp, ctx) -> None:
    ra = ctx.ra
    _with_frame = ctx.reply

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
