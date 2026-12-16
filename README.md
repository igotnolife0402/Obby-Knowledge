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
| 09 | `walkthroughs` | Real towers broken down floor by floor into the obstacles, special parts and techniques they use | `walkthroughs.stone_facility` |

The line between 01 and 02: if a part does anything beyond being a plain solid block (kills, slides, moves, wobbles, teleports, disappears, is fake), it is a special part in `foundations`. If the challenge is only the shape and spacing of plain parts, it is an `obstacles` entry.

Planned: famous games.

```
data/
  01_foundations/
    README.md                 what belongs in this category
    hitbox/                   one folder per entry
      entry.json              the entry
      images/                 pictures of it (optional)
        side_view.png
        side_view.txt         the picture's description (same name)
  02_obstacles/ ... 09_walkthroughs/
  physics.json                default physics numbers that entries point to with "physics"
  tiers.json                  the ordered difficulty tier names used in params.tiers
  measured.json               numbers measured in Roblox Studio with a bot (see docs/measured_in_studio.md)
docs/roblox_foundations.txt   reference for every physics number, unit, control and camera fact
docs/measured_in_studio.md    how the Studio measurements were made, with the result tables
schema/entry.schema.json      the exact shape of an entry
schema/stage.schema.json      the shape of a practice stage
schema/run.schema.json        the shape of one recorded run (one line of practice/runs)
practice/                     playable practice stages, solutions, recorded runs, simulator, evaluation
  stages/train/ stages/test/  one JSON layout per stage, sizes taken from the obstacles' params.tiers
  runs/                       recorded bot runs: frames, inputs, positions, result, failure cause
  sim.py                      simple physics simulator and reward function, tuned to the Studio data
  sim_practice.py             solves about 2000 stage variants in the simulator (practice/sim_data)
  evaluate.py                 scores an AI on the held-out test stages
studio/                       Luau scripts that build, solve and measure stages in Roblox Studio
scripts/build.py              validates everything and builds dist/
dist/                         generated training files (never edit by hand)
  obby_knowledge.jsonl        every entry in learning order, structured plus a flattened "text" field
  obby_qa.jsonl               chat-format training rows: every Q&A pair plus one "Explain X" row per entry
  obby_images.jsonl           one row per image: path, description, and how to recognise the entry
  obby_practice.jsonl         one chat row per training stage: the layout in words, the plan, the exact inputs
  obby_sim_practice.jsonl     thousands of simulated rows: solve a stage, diagnose a failed attempt, say when no solution exists
  spacing_by_tier.md          design table: every obstacle's size per difficulty tier
```

## Practice: from knowing to doing

Entries teach what things are and how they work. The `practice/` folder lets an AI learn to actually do them:

1. **Stages.** 79 small stages (52 train, 27 held-out test) built from the obstacle entries' difficulty tiers: long jumps, jumps up and down, wraparounds, stickouts, headhitters, precision jumps, tightropes, kill-brick hurdles and corners.
2. **Solutions.** A bot in Roblox Studio searched each stage for inputs that clear it. Every solved stage stores the exact input timeline per rig (R6 and R15) and how often it still clears with small timing and aim errors.
3. **Recorded runs.** `practice/runs/` holds successful and failed runs with every frame (position, inputs, state). Each failure is labelled with its cause: jumped too early, too late, overshot, fell short, slid off, hit a kill brick...
4. **Simulator and reward.** `practice/sim.py` replays inputs on a stage in a simple physics model tuned to the Studio measurements, and gives a reward, so an AI can practise thousands of times without Roblox.
5. **Volume.** `practice/sim_practice.py` builds every obstacle over a fine grid of sizes (about 2000 stages), solves each in the simulator, measures how forgiving the solution is, and keeps failed attempts labelled with their cause. The build turns these into thousands of chat rows in `dist/obby_sim_practice.jsonl`: how to clear a stage, what went wrong in a failed attempt and how to fix it, and an honest answer when no solution was found. They are simulated (about 85% agreement with Studio), so the Studio-verified stages stay the ground truth.
6. **Test set.** `practice/evaluate.py` scores an AI's attempts on the test stages it never trained on: clear rate, first-try rate, deaths per clear, and time compared to the bot.

See `practice/README.md` and `studio/README.md` for the details and how to regenerate everything.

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

Every number must match `docs/roblox_foundations.txt`, `data/physics.json` and `data/measured.json`. Core defaults:

| Setting | Default | Real life (1 stud = 0.28 m) |
|---|---|---|
| Stud | 1 stud | 28 cm (the old 5 cm figure is outdated) |
| WalkSpeed | 16 studs/s | about 4.5 m/s, 10 mph |
| Gravity | 196.2 studs/s² | about 54.9 m/s², 5.6 × Earth |
| JumpHeight | 7.2 studs | about 2.0 m |
| JumpPower | 50 | close to JumpHeight 7.2, not exactly equal |
| Flat jump | about 0.53 s air time, about 8.5 studs of travel (measured in Studio, `data/measured.json`) | |
| Longest gaps players clear | about 10 to 13 studs edge to edge (skill, see `obstacles.long_jump`) | |

Games often change these (speed obbies raise WalkSpeed, coils lower gravity); towers usually keep defaults. Anything uncertain goes in `notes` instead of being stated as fact. Difficulty tier sizes are community estimates (ratings vary by about one tier) and cite their sources.
