# Obby Knowledge

A structured dataset of Roblox obby (obstacle course) knowledge, built to train an AI to understand and complete obby courses. It teaches how everything in an obby works: the character's movement and physics, the obstacles a course is made of, every jump technique with real inputs and timing, glitches and their legitimacy, how obbies are built, and the culture and slang around them.

## Layout

The categories are ordered from foundation to advanced. Each builds on the ones before it.

```
data/
  general/      what obbies are: types, tower obbies, difficulty scale, slang
  mechanics/    how the character, camera and controls work, with real numbers
  obstacles/    the pieces a course is made of and how to get past each one
  jumps/        every jump and movement technique, with inputs on every platform
  glitches/     glitches, clips and exploits, with honest legitimacy notes
  building/     how obbies are made in Roblox Studio and what makes a good one
    README.md   what belongs in that category
    <slug>/     one folder per entry, e.g. data/jumps/wraparound/
      entry.json        the entry itself
      images/           pictures of it (optional)
        side_view.png   an image
        side_view.txt   its description (same name, .txt)
docs/roblox_foundations.txt  reference for every physics number, unit, control and camera fact
schema/entry.schema.json     the shape every entry follows
scripts/build.py             validates all data and builds the training files
dist/                        generated output (do not edit by hand)
  obby_knowledge.jsonl       every entry, flat, with image paths and descriptions
  obby_qa.jsonl              question/answer pairs in chat format
  obby_images.jsonl          one row per image: image path, description, entry id and summary
```

| Category | Holds | Example |
|---|---|---|
| `general` | What obbies are and how players talk about them | `general.difficulty_scale` |
| `mechanics` | Physics, studs, controls, camera, hitbox, rigs | `mechanics.movement_physics` |
| `obstacles` | One entry per obstacle type: what it is, how to recognise it, how to beat it | `obstacles.kill_bricks` |
| `jumps` | One entry per technique: inputs, timing, camera, failures | `jumps.wraparound` |
| `glitches` | Unintended tricks, whether they work, whether they are cheating | `glitches.corner_clip` |
| `building` | Studio building, scripts and design | `building.building_basics` |

Planned: `games` (famous obby games and towers), `speedrunning`.

## One entry per technique

Every technique or obstacle has exactly one entry. Different setups of the same technique stay in that entry, not in new ones: a wraparound around a pillar, around two walls, along a ledge or onto a truss is still just a wraparound, so all of them live in `jumps/wraparound` as sections of its `details`. Only make a new entry when players treat it as a different technique with its own name and inputs (a ladder flick and a truss flick are different techniques).

Before adding an entry, search every `entry.json` for the name and aliases. If it already exists, improve that entry.

## Entry format

Each entry is one `entry.json` file. Its `id` must be `<category>.<folder name>`, e.g. `data/jumps/wraparound/entry.json` has id `jumps.wraparound`. Required fields:

| field | meaning |
|---|---|
| `id` | unique, `category.slug` |
| `category` | folder name |
| `name` | the common name |
| `aliases` | other names players really use (never invented ones) |
| `summary` | one sentence |
| `details` | full explanation: how it works, inputs, timing, camera, pitfalls |
| `tags` | search / filter words |
| `qa` | list of `{q, a}` training pairs, phrased the way players ask |

Optional: `steps` (how to do it), `difficulty` (1-10), `version` (`R6`, `R15`, `both`), `works_in_most_games`, `considered_cheating`, `notes` (caveats and uncertainty), `related` (ids of linked entries), `images` (list of `{file, description}`).

## Adding images

1. Open the entry's folder, e.g. `data/jumps/wraparound/images/`.
2. Drop in an image (`.png`, `.jpg`, `.jpeg`, `.webp` or `.gif`) with a clear name, e.g. `top_view.png`.
3. Next to it, make a text file with the same name, `top_view.txt`, describing what the image shows: the setup, where the player is, what the correct path or input is. Write it the way you would explain the picture to someone who cannot see it.
4. Run `python scripts/build.py`. It fails if an image has no description.

Instead of a `.txt` file, a description can also go in `entry.json`:

```json
"images": [{"file": "top_view.png", "description": "Top-down view of a right-hand wraparound..."}]
```

## Adding an entry or a new category

1. Make the folder `data/<category>/<slug>/` (a new category is a new `<category>` folder with a `README.md` saying what belongs in it).
2. Put `entry.json` in it with `id` = `<category>.<slug>` and `category` = `<category>`.
3. Add an `images/` folder if you have pictures.
4. Run `python scripts/build.py`.

## Building the dataset

```
python scripts/build.py
```

Validates every entry (required fields, unique ids, id matches its folder, `related` ids exist, every image has a description) and writes `dist/`.

## Notes on accuracy

Every number must match `docs/roblox_foundations.txt`. Core defaults:

| Setting | Default | Real life (1 stud = 0.28 m) |
|---|---|---|
| Stud | 1 stud | 28 cm (the old 5 cm figure is outdated) |
| WalkSpeed | 16 studs/s | about 4.5 m/s, 10 mph |
| Gravity | 196.2 studs/s² | about 54.9 m/s², 5.6 × Earth |
| JumpHeight | 7.2 studs | about 2.0 m |
| JumpPower | 50 | close to JumpHeight 7.2, not exactly equal |
| Flat jump | about 0.54 s air time, about 8.7 studs travel | |

Individual games often change these (speed obbies raise WalkSpeed, coils lower gravity); towers usually keep defaults.

## What a good entry has

- How it works mechanically, not just a definition.
- Real inputs for PC, mobile and controller, plus timing and camera.
- R6 vs R15 differences where they matter.
- For tricks: whether it still works, works in most games, and is considered cheating.
- Every alias players really use, and no made-up names.
- Uncertain facts go in `notes` instead of being stated as fact.
