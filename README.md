# Legend Of Zelda: Link's Awakening DX: Randomizer – Door Shuffle
Or, LADXR Doors for short.

This is the **doors** branch of LADXR: a fork that adds **door randomization** to the dungeons, plus a matching **door tracker**.
Everything else (item randomizer, settings, logic) comes from the original LADXR.

## What is this?

For the original randomizer, see https://daid.github.io/LADXR/

This branch shuffles how the rooms inside the dungeons are connected. Doors, stairs and openings lead to different rooms than in the original game, so every dungeon has to be explored and mapped again.

### Door shuffle modes

* **Basic**: The rooms of each dungeon are shuffled within that dungeon.
* **Grouped**: Like Full, but the nine dungeons are split into three random groups of three that only swap rooms with each other. Finding out which dungeons belong together is up to you.
* **Full**: The rooms of all nine dungeons (D1–D8 and the Color Dungeon) are mixed, so a room from D8 can turn up in D2. The entrance rooms are swapped with each other (except in D7), so the first room no longer tells you which dungeon you are in. Some rooms always stay in their own dungeon, such as the boss rooms, the D7 ball and pillar rooms, and the middle of D7 3F, which is replaced when the tower collapses. Miniboss rooms with a warp are only swapped with each other, so each of D1–D8 has exactly one. The miniboss itself stays in its dungeon unless *Miniboss shuffle* is on. Keys, map and compass always count for the dungeon you are in.

In all modes, the door for the Nightmare Key can be at the top of any suitable room in the dungeon. The old room before the boss becomes a normal room. In D7 the door stays in its room.

With *Instrument rooms: Mixed* (all modes), the instrument is no longer right behind the boss. Its room can be behind any suitable door of its dungeon, so you may find it without fighting the boss. The dungeon goes on behind the boss instead, sometimes only a bit, sometimes most of it, and the only way there is through the boss room. If something you need is in there, you have to go back in. D7 stays as it is.

Two more options work with all modes. *Sidescrollers* swaps the 2D sections below the stairs (*Sections only*), or also the stairs themselves (*Mixed*), so any staircase can lead to any other staircase of the same dungeon. Seven pairs have no 2D section in between and lead straight to each other. In the original these are the five pairs of D7 and two pairs in D3. *None* shuffles the stairs like *Mixed*, but removes the 2D sections altogether: every staircase leads straight to another one, and only the fights against Angler Fish and Evil Eagle remain in 2D. For this, the holes in Moldorm's room become normal pits, the key of D4 169 stays in its room, and D5 18D gets a staircase instead of the diving spot. With *Dropdowns: Mixed*, the holes on D7 2F lead to random spots, and the holes in the D1 boss room lead to the 2D section below it with every boss (except with *Sidescrollers: None*). With both on *Mixed*, that section comes out at a random staircase of D1, so falling down there can be the way forward.

With *Decoupled*, going back through a door usually leads to a different room than the one you came from. Key doors, bombable walls, one-way doors and the Nightmare Key door stay connected both ways, and stairs are not affected. In the tracker, every connection then only counts in the direction of its arrow. It shows the ways out of the current room, and all ways in and out of a room when you point at it.

### Overworld shuffle

With *Overworld shuffle*, the screen edges of the overworld lead to other screens. There are two kinds:

**Wild:** every exit leads to a random screen. Right edges always lead to left edges and bottom to top, land to land and water to water, and the way back leads to where you came from. All shuffled parts of the overworld stay connected, and every layout is checked with the item logic.

**Grid:** the screens are arranged anew on a 16x16 map, so going right, right and down leads to the same screen as down, right and right. If an exit has no counterpart on the next screen, it is closed and Link bumps against it. The same goes for the border of the map. The map in the game shows the new arrangement. About 5 of 100 exits are closed, and every screen can be reached. Rolling a seed takes longer, usually 5 to 20 seconds more.

Some places stay in one piece, only the ways in and out of them are shuffled: Kanalet Castle with its walls and moat, the signpost maze, the pothole maze near Richard's Villa and the roof of Turtle Rock. With Grid, the raft ride with the river and the raft shop, and the waterfall above Angler's Tunnel do so as well. The raft ride, the sea around the island and jumps down a ledge at the edge of the screen stay as they are. With Grid, jumps down a ledge at the bottom edge are closed. Screen edges that only the flying rooster could reach are closed.

The logic knows every screen by itself: bushes, rocks, water, pits, enemies and statues in the way. One pit in a row needs the feather, two or three need feather and boots. With hard, glitched and hell logic, the tricks are only expected inside caves and dungeons. It also works together with door shuffle. The ROM then grows from 1 MB to 2 MB, because both need a lot of room for their tables.

### What the door shuffle takes care of

* **Solvable seeds.** Every layout is checked with the item logic before it is used. This includes keys, one-way passages, drops, switch states, miniboss portals and dungeon-specific puzzles such as the D7 pillars and ball.
* **No loose ends.** Every exit has a partner. Dead-end chains can happen, but no door leads nowhere.
* **Puzzles stay together.** Rooms that only work together always end up in the same dungeon, for example the four Master Stalfos fights or the D4 tile puzzle and the room that shows its solution.
* **Correct graphics.** In Grouped and Full, rooms from other dungeons keep the floor and walls of the dungeon they are in, while statues, decorations and enemies show their own graphics.
* **Dungeon info at a glance.** Inside a dungeon the status bar shows the small keys you are carrying (X for more than nine) and the Nightmare Key once you have it.
* **Chest and key counter.** Open the status window with Select in the Start menu while inside a dungeon to see how many chests and checks you have already collected in it, and how many of its small keys you have found. The total number of small keys is revealed by the dungeon map, the total number of chests by the compass (?? until then). If the seed has no maps and compasses, the totals are always shown.

### Not compatible with door shuffle

These overworld options are not available together with door shuffle and are hidden in the web UI: *Dungeon chain*, *Random overworld* and *ALttP overworld*. *No dungeons* turns door shuffle off, but it works together with overworld shuffle.

## Door tracker

The branch comes with a door tracker that runs in the browser. It shows the rooms of every dungeon with their numbered exits, and lets you note which exit leads where while you play.

In the web UI the tracker is available at `/tracker/`.

The shuffled overworld has its own page, *Overworld* in the top left corner of the tracker (`/tracker/overworld.html`). Choose *Wild* or *Grid* at the top left to match your seed. It draws a new map from the connections you find, can switch to the original map, and searches the way to a screen, a place or a check with the items you have. Click an exit and then the exit where you came out, or let the autotracker fill it in through Magpie. It needs no ROM and shows nothing you have not found yourself.

If you play Basic with *Sidescrollers*, *Dropdowns* or *Decoupled*, set them in the tracker's menu (⋯) as well. With Grouped and Full they are read from the ROM.

To use the autotracker with Grouped or Full, load the ROM you are playing into the tracker once per seed (button *Load ROM*). The file is only read in your browser.

## Usage

The only requirements are: to use python3, and the English v1.0 ROM for Links Awakening DX.

The proper SHA-1 for the rom is `d90ac17e9bf17b6c61624ad9f05447bdb5efc01a`.

Basic usage:
`python3 main.py zelda.gbc`

With door shuffle:
```
python3 main.py zelda.gbc -s doorshuffle=basic
python3 main.py zelda.gbc -s doorshuffle=grouped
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
* `patches/roomMix.py`: Moves rooms into other dungeons (Full): room data, identity of the moved rooms, colors and room-specific code.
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

## AI disclaimer

The door and overworld shuffle code in this branch (room data, layout generation, logic, ROM patches) and the door tracker were written with the help of an AI assistant (Claude by Anthropic). The results were tested by playing generated seeds, but there may still be bugs. If you find a problem, please open an issue with the seedhash and the short string.
