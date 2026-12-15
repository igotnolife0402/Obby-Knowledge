# Obby Knowledge

A structured dataset of Roblox obby (obstacle course) knowledge, organized by category, built for training and grounding AI models.

## Layout

```
data/
  general/general.jsonl      core concepts, mechanics, physics numbers, difficulty scales, building
  jumps/jumps.jsonl          every type of jump and movement technique
  glitches/glitches.jsonl    glitches, clips and exploits-adjacent tricks (with legitimacy notes)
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

Physics numbers are Roblox defaults (WalkSpeed 16, JumpHeight 7.2 / JumpPower 50, Gravity 196.2). Individual games can change them. Glitches are patched or changed by Roblox updates over time; entries say when something is unreliable.
