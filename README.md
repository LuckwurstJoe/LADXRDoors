# Legend Of Zelda: Link's Awakening DX: Randomizer – Door Shuffle
Or, LADXR Doors for short.

This is the **doors** branch of LADXR: a fork that adds **door randomization** to the dungeons, plus a matching **door tracker**.
Everything else (item randomizer, settings, logic) comes from the original LADXR.

## What is this?

For the original randomizer, see https://daid.github.io/LADXR/

This branch shuffles how the rooms inside the dungeons are connected. Doors, stairs and openings lead to different rooms than in the original game, so every dungeon has to be explored and mapped again.

### Door shuffle modes

* **Basic**: The rooms of each dungeon are shuffled within that dungeon.
* **Full**: The rooms of D1–D6 are mixed across those six dungeons, so a room from D3 can turn up in D5. D7, D8 and the Color Dungeon are shuffled like in Basic.

### What the door shuffle takes care of

* **Solvable seeds.** Every layout is checked with the item logic before it is used. This includes keys, one-way passages, drops, switch states, miniboss portals and dungeon-specific puzzles such as the D7 pillars and ball.
* **No loose ends.** Every exit has a partner. Dead-end chains can happen, but no door leads nowhere.
* **Puzzles stay together.** Rooms that only work together always end up in the same dungeon, for example the four Master Stalfos fights or the D4 tile puzzle and the room that shows its solution.
* **Correct graphics.** In Full, rooms from other dungeons keep the floor and walls of the dungeon they are in, while statues, decorations and enemies show their own graphics.
* **Chest counter.** Open the status window with Select in the Start menu while inside a dungeon to see how many chests and checks you have already collected in it.

### Not compatible with door shuffle

These overworld options are not available together with door shuffle and are hidden in the web UI: *No dungeons*, *Dungeon chain*, *Random overworld* and *ALttP overworld*.

## Door tracker

The branch comes with a door tracker that runs in the browser. It shows the rooms of every dungeon with their numbered exits, and lets you note which exit leads where while you play.
With the Magpie autotracker connected, rooms are placed and connected automatically.

In the web UI the tracker is available at `/tracker/`.

## Usage

Basic usage:
`python3 main.py zelda.gbc`

With door shuffle:
```
python3 main.py zelda.gbc -s doorshuffle=basic
python3 main.py zelda.gbc -s doorshuffle=full
```

The script will generate a new rom with item locations and doors shuffled. There are many options, see `-h` on the script for details.

There's also a little helper that launches the web UI locally:

`python3 launch_web_ui.py`

To build the web UI as a static package for a web server:

`python3 build_web.py [target folder]` (default: `work/web`)

## Development

Important bits of this branch:
* `doorshuffle/*.py`: Room data for each dungeon (exits, areas inside the rooms, requirements), layout generation and the logic for the shuffled doors. `doorshuffle/full.py` handles mixing rooms across dungeons.
* `patches/doorShuffle.py` and `patches/bank3e.asm/doorshuffle.asm`: The ROM patches that redirect room transitions.
* `patches/dungeonGfx.py` and `patches/bank3e.asm/dungeongfx.asm`: Graphics of rooms in foreign dungeons (Full).
* `patches/dungeonChecks.py` and `patches/bank3e.asm/dungeonchecks.asm`: The chest counter in the status window.

Inherited from LADXR:
* `randomizer.py`: Contains the actual logic to randomize the rom, and checks to make sure it can be solved.
* `logic/*.py`: Contains the logic definitions of what connects to what in the world and what it requires to access that part.
* `locations/*.py`: Contains definitions of location types, and what items can be there. As well as the code on how to place an item there. For example the Chest class has a list of all items that can be in a chest. And the needed rom patch to put that an item in a specific chest.
* `patches/*.py`: Various patches on the code that are not directly related to a specific location. But more general fixes.

## Credits

* Based on [LADXR](https://github.com/daid/LADXR) by daid and contributors.
* Door tracker based on [ALTTPR Door Tracker](https://github.com/Sacko-AuSdL/ALTTPR_Door_Tracker) by Sacko.
* Autotracking via [Magpie](https://github.com/kbranch/Magpie) by kbranch.

## AI Usage of this branch

The door shuffle code in this branch (room data, layout generation, logic, ROM patches) and the door tracker were written with the help of an AI assistant (Claude by Anthropic). The results were tested by playing generated seeds, but there may still be bugs. If you find a problem, please open an issue with the seed and the room number.
