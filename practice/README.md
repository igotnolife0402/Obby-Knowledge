# Practice: generated stages, verified solutions, recorded runs

The entries in `data/` explain obstacles in words. This folder gives an AI something to **practise on and be tested with**: stages built from plain parts, each solved by a bot in real Roblox Studio, with every attempt recorded frame by frame.

| Path | What it holds |
|---|---|
| `stages/train/*.json` | Training stages, one obstacle each, with the plan and the bot's verified solution per rig |
| `stages/test/*.json` | Held-out test stages. Their sizes sit between the training values, so they measure whether an AI generalises instead of memorising |
| `runs/<split>/<stage>__<rig>.jsonl` | Recorded Studio runs: the solution replay, other successes, and failures labelled with a cause |
| `generate_stages.py` | Builds the stages from each obstacle's sizes and tiers (`params.tiers` in the entries) |
| `import_studio.py` | Builds the bot's queue, and imports its results into stages and runs |
| `inbox_server.py` | Local HTTP server the Studio bot posts results to (Studio cannot write files) |
| `sim_practice.py` | Solves about 2000 stage variants (every obstacle over a fine grid of sizes) in the simulator, with robustness and labelled failed attempts, into `sim_data/sim_stages.jsonl.gz`. Test-stage sizes are left out. Runs on 2 low-priority workers by default |
| `sim.py` | A fast simulator and reward function, calibrated on the Studio runs |
| `evaluate.py` | Scores an AI's attempts on the test set, and checks the simulator against Studio |

Formats: `schema/stage.schema.json` and `schema/run.schema.json`. How the bot is run: `studio/README.md`.

## Stages

Stages cover these obstacles:

- long jumps
- jump ups and jump downs
- wraparounds and stickouts
- headhitters
- precision jumps
- tightropes
- hurdles over kill bricks
- corner jumps

Coordinates are the same in every stage:

- Forward is +z.
- The start platform's front edge is z = 0.
- Its top is y = 1.
- x is sideways, with +x to the right.

`scripts/build.py` turns each training stage into a chat row in `dist/obby_practice.jsonl`:

- The question describes the layout in words.
- The answer gives the plan, then the exact inputs that cleared the stage in Studio.
- It also says how robust those inputs are to small timing and steering errors.

A stage the bot could not solve says so. That is useful data too: some headhitters with a low ceiling cannot be cleared with default physics.

## Recorded runs

Each run has the following:

- **Frames, about 60 per second:**
  - time
  - root position
  - the move direction sent
  - whether jump was pressed
  - the Humanoid state
- **Result:** cleared, fell, died_kill or timeout.
- **Cause, for failed runs:** a label such as "jumped too late: walked off the edge before the jump started" or "too low: reached the landing below its top and slid off its side". `import_studio.py` sets these labels from the frames using rules; nobody checked them by hand.

These runs are ready for imitation learning (copy the successful inputs) and for learning from mistakes (each failure is paired with its cause and with a nearby success). Human recordings can be added in the same format with `"kind": "human"`.

## Simulator and reward

`sim.py` is a box-and-point model, not Roblox's engine. Its run speed, jump rise, air time, edge grace and ledge climbing come from `data/measured.json`. Its one free setting, the landing margin, is fitted to the Studio runs, and `python -I practice/evaluate.py --sim-agreement` reports how often it agrees with Studio. Use it to score many attempts cheaply. `reward()` gives:

- 1 for a clear, minus a little for time
- up to 0.5 for progress toward the goal
- -1 for a kill brick

Check anything that matters in Studio.

## Measuring an AI

Have the AI attempt the test stages, either in Studio with `studio/bot_bench.lua` or in its own environment. Log one line per attempt, `{"stage", "rig", "result", "time"}`. Then run:

```
python -I practice/evaluate.py attempts.jsonl
```

It reports, per obstacle and overall:

- clear rate
- first-try rate
- deaths before the first clear
- clear time compared with the bot's

`--baseline` shows how many test stages the bot itself solved.

## Regenerating

```
python -I practice/generate_stages.py      # keeps solutions already imported
```

Then re-solve in Studio (see `studio/README.md`) and run `python -I scripts/build.py`.
