# Open-source audit (2026-12-17)

**Status:** the license recommendation and the provenance wording below are applied: `LICENSE` (MIT),
`games/chrono_trigger/LICENSE` (GPL-3.0) with its `NOTICE`, SPDX lines in the adapter's files, the license
fields in `pyproject.toml`, and a License section in the README. The old screenshot was stripped from
history the same day (below), so nothing in this audit blocks publishing any more.

The repo is close to publishable. Three things stand in the way: there is no license yet, part of the Chrono
Trigger adapter derives from GPL-3.0 code, and one old commit holds a copyrighted game frame. Secrets, personal
information and dependencies are clean.

## Recommended license

**MIT for the project, GPL-3.0 for `games/chrono_trigger/`.**

- **The core is our own work.** `retro_agent/`, `bin/`, `devpage/`, `tests/` and the docs were written from
  RetroArch's documented command interface and this project's own design. MIT matches the other public repos and
  keeps the reusable part (`retro_agent/` and the adapter contract) open to anyone, including people writing
  adapters for other games.
- **The Chrono Trigger adapter is not clean of GPL code.** The headers of `nav.py`, `world.py` and `battle.py`
  say they reimplement facts "from the documentation" of open-game-access (GPL-3.0). The development transcripts
  show more than that: before writing them, the sessions read whole sections of its C++ source,
  `Core/ct_adapter.cpp`. They read the exit and tile-index code, the sub-tile probe and route code, the world map
  section and the height gate. Facts such as RAM addresses and table layouts are not copyrightable, but code
  written by reading another program's code closely can be a derivative work. The safe reading is that the
  adapter must carry the GPL.
- **GPL-3.0-only, the version open-game-access uses.** If that project is GPL-3.0-only, a derivative cannot
  offer "or later". GPL-3.0-only is safe either way.
- **The split works.** MIT code can be combined with GPL code. Anyone who distributes the core alone gets MIT
  terms; anyone who distributes it with the Chrono Trigger adapter follows the GPL for the combination.

Alternatives:

| Option | For | Against |
|---|---|---|
| MIT core, GPL-3.0 adapter (recommended) | Honest about provenance; the reusable core stays permissive | Two licenses to explain |
| GPL-3.0 for everything | One license; simplest | The core becomes copyleft for no reason of its own; differs from the other public repos |
| MIT for everything | Matches the other repos | Not defensible for `nav.py`, `world.py` and `battle.py` without a clean-room rewrite, which the same sessions cannot credibly do |

What applying it takes:

- a root `LICENSE` (MIT, "Copyright (c) 2026 E. T. Carter", as in the other public repos);
- `games/chrono_trigger/LICENSE` with the GPL-3.0 text and a short header naming open-game-access as the source;
- `license` and `authors` in `pyproject.toml`, and a License section in the README;
- the headers of `nav.py`, `world.py` and `battle.py` and the README's credit line changed to say the files were
  written after reading open-game-access's documentation and source, not only its documentation.

## Must fix before publishing

1. **The old screenshot was in history. Done.** The commit "README with a screenshot" added `docs/screenshot.jpg`
   as a Chrono Trigger frame, and a later README commit replaced it with the dev page's charts. That one blob
   was stripped from every commit with `git filter-repo --strip-blobs-with-ids`. All 272 commits are kept, the
   current files are unchanged (same tree), and the 262 commits from the screenshot onwards have new IDs. The
   repo had no remote, so no published copy holds the old commits.
2. **License files**, as above.
3. **Provenance wording** in the three adapter headers and the README, as above.

## Checked and clean

| Check | Result |
|---|---|
| Secrets in history (`gitleaks git`, 267 commits) | None |
| Secrets in the working tree | One hit, in the git-ignored `runtime/retroarch.cfg`: RetroArch's stock Discord client ID, a public constant |
| Personal names, emails, home paths, host names (tree and every version in history) | None. Commits use the same byline and email as the other public repos |
| Commit messages | No names or private details |
| Work project names and location coordinates | None (only the game's own "Portal" place names) |
| Ignored data | `runtime/` (notes, 1.1 GB of session logs, frames, saves, cheat log), `.env`, `.venv` and caches are ignored and were never committed |
| ROMs and ROM-derived data | None committed. `nav.py` reads the exit table from the user's own ROM at run time |
| Data files (`games/chrono_trigger/data/`) | Location names from GitExl/CTViewer (MIT), item and enemy names from Pseudoarc/ctrando (MIT); both notices are in `data/SOURCES.md` |
| Other sources consulted | dscotton/ct_disassembly (CC0) for RAM labels; a ChronoRET RAM map (the GitHub repo of that name is MIT; the download URL was not recorded); pendulum-of-despair (Apache-2.0); RetroArch's source (GPL-3.0), read to learn its command interface, which `retroarch.py` talks to as a client over UDP |
| `GUIDE.md` | Written from fan walkthroughs (Thonky, Caves of Narshe and others), with source tags on single-source claims. Three distinctive sentences searched word for word turned up no copies. That is a spot check, not a full comparison |
| Game text in the docs | Short quotes of dialogue and menu text in the journal and report, used as commentary |
| Images | The only committed image is now the dev page's own charts, with no game art |
| Clean install | From `git archive HEAD`: `uv sync --locked` works (`mcp` 1.30.0, Pillow 13.0.0) and the tests pass |
| Dependencies | `mcp` (MIT) and Pillow (MIT-CMU), both permissive |

## Worth knowing, not blocking

- **macOS only.** The scripts are zsh, `bin/play` uses `open -g`, and the nightly's path is
  `~/Applications/RetroArch Nightly.app`. The README should say so.
- **Trademark.** "Chrono Trigger" is used to name the game the adapter supports. A one-line "not affiliated with
  Square Enix" note in the README is customary.
- **Headless runs assume Claude Code** on a claude.ai subscription; the README's Playing section covers that.
- **The run's docs are candid.** The report, journal and recap describe five memory edits, costs and the
  developer's interventions. That is a strength for a public write-up; nothing in them is private.
