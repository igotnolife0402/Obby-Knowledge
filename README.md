# Obby Knowledge

A structured dataset of Roblox obby (obstacle course) knowledge, organized by category, built for training and grounding AI models.

## Layout

```
data/
  general/general.jsonl      core concepts, mechanics, physics numbers, difficulty scales, building
  jumps/jumps.jsonl          every type of jump and movement technique
  glitches/glitches.jsonl    glitches, clips and exploits-adjacent tricks (with legitimacy notes)
docs/roblox_foundations.txt  reference for every physics number, unit, control and camera fact
schema/entry.schema.json     the shape every entry follows
scripts/build.py             validates all data and builds the training files
dist/                        generated output (do not edit by hand)
  obby_knowledge.jsonl       every entry, flat
  obby_qa.jsonl              question/answer pairs in chat format
```

## Entry format

One JSON object per line (JSONL). Required fields:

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

Optional: `steps` (how to do it), `difficulty` (1-10), `version` (`R6`, `R15`, `both`), `works_in_most_games`, `considered_cheating`, `notes`.

## Building the dataset

```
python scripts/build.py
```

Validates every entry (required fields, unique ids, category matches folder) and writes `dist/`.

## Adding a new category

1. Make `data/<category>/<category>.jsonl`.
2. Add entries with `id` starting `<category>.` and `category` set to `<category>`.
3. Run `python scripts/build.py`.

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
