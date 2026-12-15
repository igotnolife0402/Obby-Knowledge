# Obby Knowledge

A structured dataset of Roblox obby (obstacle course) knowledge, built to train an AI to understand and complete obby courses. It teaches everything a player needs: how the character and camera move, what every obstacle looks like and does, how to perform every technique with real inputs and timing, which glitches exist and whether they are allowed, what kinds of courses exist, how they are built, and how players talk about them.

## How the dataset is organised

The data is laid out as a learning path. Folders are numbered in the order an AI (or a new player) should learn them; each builds on the ones before it.

| # | Folder | What it teaches | Example |
|---|---|---|---|
| 01 | `foundations` | Core movement (character, camera, controls, real numbers) and every special part with its own mechanic: kill bricks, ice, conveyors, teleporters, seesaws, moving parts, trusses... | `foundations.kill_bricks` |
| 02 | `obstacles` | Jump layouts made only from plain parts: long jumps, wraparounds, stickouts, headhitters... with sizes per difficulty tier | `obstacles.wraparound` |
| 03 | `techniques` | Skills the player performs: wallhops, flicks, truss glides... with inputs, timing, camera | `techniques.wallhop` |
| 04 | `glitches` | Unintended tricks and exploits, and whether they are allowed | `glitches.corner_clip` |
| 05 | `courses` | Whole obbies: types, tower obbies, the difficulty scale | `courses.difficulty_scale` |
| 06 | `building` | How obbies are made in Roblox Studio and why | `building.building_basics` |
| 07 | `culture` | Slang and terms players use, speedrunning, rage | `culture.terminology` |
| 08 | `skills` | How to play well: reading stages, practice, nerves, device settings | `skills.reading_a_stage` |

The line between 01 and 02: if a part does anything beyond being a plain solid block (kills, slides, moves, wobbles, teleports, disappears, is fake), it is a special part in `foundations`. If the challenge is only the shape and spacing of plain parts, it is an `obstacles` entry.

Planned: famous games and towers.

```
data/
  01_foundations/
    README.md                 what belongs in this category
    hitbox/                   one folder per entry
      entry.json              the entry
      images/                 pictures of it (optional)
        side_view.png
        side_view.txt         the picture's description (same name)
  02_obstacles/ ... 08_skills/
  physics.json                default physics numbers that entries point to with "physics"
  tiers.json                  the ordered difficulty tier names used in params.tiers
docs/roblox_foundations.txt   reference for every physics number, unit, control and camera fact
schema/entry.schema.json      the exact shape of an entry
scripts/build.py              validates everything and builds dist/
dist/                         generated training files (never edit by hand)
  obby_knowledge.jsonl        every entry in learning order, structured plus a flattened "text" field
  obby_qa.jsonl               chat-format training rows: every Q&A pair plus one "Explain X" row per entry
  obby_images.jsonl           one row per image: path, description, and how to recognise the entry
  spacing_by_tier.md          design table: every obstacle's size per difficulty tier
```

## What an entry looks like

Every entry answers the same fixed questions, so the AI always learns a technique or obstacle the same way. They live in `sections`:

| Section | The question it answers |
|---|---|
| `recognize` | How do I spot this in a course? |
| `ai_perception` | How does an AI spot it from screenshots or video frames, and what can fool it? |
| `how_it_works` | What happens and why? (required) |
| `when_to_use` | When is this the right choice, and when not? |
| `inputs` | What do I press on `pc`, `mobile` and `controller`? |
| `timing` | When exactly do I press it? |
| `camera` | Where should the camera be? |
| `failures` | What goes wrong, and how do I fix it? (list of "problem -> fix") |
| `variants` | What different setups of this same thing exist? (list of `{setup, description}`) |
| `r6_vs_r15` | Does the avatar rig change it? |
| `game_changes` | What if the game changes WalkSpeed, gravity or jump? |
| `reliability` | Does it still work, in most games, and is it cheating? |

A section is only filled when there is something real to say. Which sections matter most depends on the category; each category's `README.md` says which.

Other fields:

| Field | Meaning |
|---|---|
| `id` | `<category>.<folder name>`, e.g. `obstacles.wraparound` (required) |
| `category` | Folder name without the number, e.g. `obstacles` (required) |
| `name` | The common name (required) |
| `aliases` | Other names players really use, never invented ones (required) |
| `summary` | One sentence (required) |
| `tags` | Search words (required) |
| `qa` | `{q, a}` pairs phrased the way players ask (required) |
| `steps` | Ordered steps to perform it |
| `difficulty` | 1 to 10 |
| `version` | `R6`, `R15` or `both` |
| `works_in_most_games`, `considered_cheating` | true / false |
| `notes` | Caveats and anything uncertain |
| `params` | Numbers: `values` (`{name, value, unit, note}` sizes, speeds, periods, limits) and `tiers` (how the main size grows per difficulty tier, with tier names from `data/tiers.json`) |
| `physics` | Keys of `data/physics.json` the entry depends on; the build adds their values to the training text |
| `requires` | Ids to learn first |
| `counters` | On techniques and glitches: the obstacles and special parts it gets past (the build adds the reverse, `countered_by`) |
| `sources` | URLs or files the facts come from |
| `related` | Other loosely related ids |
| `images` | `{file, description}` list (or use `.txt` files beside the images) |

## One entry per technique

Every technique, obstacle or concept has exactly one entry. Different setups of the same thing go in its `variants`, not in new entries: a wraparound around a pillar, around two walls, along a ledge or onto a truss is still just a wraparound. Only make a new entry when players treat it as a different technique with its own name and inputs (a ladder flick and a truss flick are different). The build rejects two entries sharing a name or alias.

## Adding images

1. Open the entry's folder, e.g. `data/02_obstacles/wraparound/images/`.
2. Drop in an image (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` or `.svg`) with a clear name, e.g. `top_view.png`.
3. Next to it, make `top_view.txt` describing what the image shows: the setup, where the player is, the correct path or input. Write it for someone who cannot see the picture.
4. Run `python scripts/build.py`. It fails if an image has no description.

## Adding an entry or a category

1. Search every `entry.json` for the name and aliases first. If it exists, improve it.
2. Make `data/<NN>_<category>/<slug>/entry.json` with `id` = `<category>.<slug>` and `category` = `<category>`, and an empty `images/` folder.
3. A new category is a new numbered folder with a `README.md` saying what belongs in it and which sections matter.
4. Run `python scripts/build.py` and fix everything it reports.

The build checks: required fields, no unknown fields or sections, id matches its folder, category folders are numbered and have a README, `related`/`requires`/`counters` ids exist, `counters` point at obstacles or special parts, `physics` keys exist, tier names exist and go from easiest to hardest, no name or alias is shared by two entries, and every image has a description.

## Accuracy

Every number must match `docs/roblox_foundations.txt` and `data/physics.json`. Core defaults:

| Setting | Default | Real life (1 stud = 0.28 m) |
|---|---|---|
| Stud | 1 stud | 28 cm (the old 5 cm figure is outdated) |
| WalkSpeed | 16 studs/s | about 4.5 m/s, 10 mph |
| Gravity | 196.2 studs/s² | about 54.9 m/s², 5.6 × Earth |
| JumpHeight | 7.2 studs | about 2.0 m |
| JumpPower | 50 | close to JumpHeight 7.2, not exactly equal |
| Flat jump | about 0.54 s air time, about 8.7 studs of root travel | |
| Longest gaps players clear | about 10 to 13 studs edge to edge (skill, see `obstacles.long_jump`) | |

Games often change these (speed obbies raise WalkSpeed, coils lower gravity); towers usually keep defaults. Anything uncertain goes in `notes` instead of being stated as fact. Difficulty tier sizes are community estimates (ratings vary by about one tier) and cite their sources.
