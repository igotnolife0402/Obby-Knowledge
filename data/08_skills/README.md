# 08 skills

How to play obbies well rather than what is in them: reading a stage, learning from deaths, practising hard jumps, staying calm, and setting up your device (graphics, camera sensitivity, mobile and controller play). Builds on every earlier category.

Sections that matter most here: how_it_works, when_to_use, inputs (for device entries) and failures.

Fields that matter most in this category:

- `ai_perception`: how an AI reads the same thing from screenshots or frames (size against the 5-stud character, colours and motion, what the camera hides, what can fool it). Filled for every entry where it makes sense.
- `params.values`: the real numbers behind the advice (gap limits, jump numbers, alignment key step, frame and physics rates, control layout). Values chosen by the player or game say "set per player" or "set per game" instead of a guess.
- `physics`: keys of `data/physics.json` the advice depends on (for example `flat_jump_travel`, `max_rise`, `physics_rate`).
- `requires`: what to learn first. `skills.reading_a_stage` reads the layout (the `obstacles`) and then spots the special parts (the `foundations`), so it requires both.
- `sources`: `docs/roblox_foundations.txt` and any URL used.

`counters` is not used here; it belongs to techniques and glitches.
