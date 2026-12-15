# Obby Knowledge

A structured dataset of Roblox obby (obstacle course) knowledge, organized by category, built for training and grounding AI models.

## Layout

```
data/
  general/                   core concepts, mechanics, physics numbers, difficulty scales, building
  jumps/                     every type of jump and movement technique
  glitches/                  glitches, clips and exploits-adjacent tricks (with legitimacy notes)
    <slug>/                  one folder per entry, e.g. data/jumps/wraparound/
      entry.json             the entry itself
      images/                pictures of it (optional)
        side_view.png        an image
        side_view.txt        its description (same name, .txt)
docs/roblox_foundations.txt  reference for every physics number, unit, control and camera fact
schema/entry.schema.json     the shape every entry follows
scripts/build.py             validates all data and builds the training files
dist/                        generated output (do not edit by hand)
  obby_knowledge.jsonl       every entry, flat, with its image paths and descriptions
  obby_qa.jsonl              question/answer pairs in chat format
  obby_images.jsonl          one row per image: image path, description, entry id and summary
```

## Adding images

1. Open the entry's folder, e.g. `data/jumps/wraparound/images/`.
2. Drop in an image (`.png`, `.jpg`, `.jpeg`, `.webp` or `.gif`) with a clear name, e.g. `top_view.png`.
3. Next to it, make a text file with the same name, `top_view.txt`, describing what the image shows: the setup, where the player is, what the correct path or input is. Write it the way you would explain the picture to someone who cannot see it.
4. Run `python scripts/build.py`. It fails if an image has no description.

Instead of a `.txt` file, a description can also go in `entry.json`:

```json
"images": [{"file": "top_view.png", "description": "Top-down view of a right-hand wraparound..."}]
```

## Entry format

Each entry is one `entry.json` file. Its `id` must be `<category>.<folder name>`, e.g. `data/jumps/wraparound/entry.json` has id `jumps.wraparound`. Required fields:

| field | meaning |
|---|---|
| `id` | unique, `category.slug` |
| `category` | folder name |
| `name` | the common name |
| `aliases` | other names players use |
| `summary` | one sentence |
| `details` | full explanation |
| `tags` | search / filter words |
| `qa` | list of `{q, a}` training pairs |

Optional: `steps` (how to do it), `difficulty` (1-10), `version` (`R6`, `R15`, `both`), `works_in_most_games`, `considered_cheating`, `notes`, `images` (list of `{file, description}`).

## Building the dataset

```
python scripts/build.py
```

Validates every entry (required fields, unique ids, id matches its folder, every image has a description) and writes `dist/`.

## Adding an entry or a new category

1. Make the folder `data/<category>/<slug>/` (a new category is just a new `<category>` folder).
2. Put `entry.json` in it with `id` = `<category>.<slug>` and `category` = `<category>`.
3. Add an `images/` folder if you have pictures.
4. Run `python scripts/build.py`.

Planned categories: obstacles, building/scripting, famous games and towers, speedrunning, terminology/slang.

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
- Every alias players use; variants that are their own technique get their own entry.
- Uncertain facts go in `notes` instead of being stated as fact.
