# 01 foundations

Learn this first. Everything that changes how the character moves or survives, with real numbers.

It has two groups:

**Core movement.** How the character, camera and controls work: movement physics (WalkSpeed, gravity, jump height, air time, jump distance), acceleration and air control, studs and real-life scale, part shapes, slopes, materials and friction, controls on PC/mobile/controller, auto jump, camera and shift lock, alignment keys, character facing, the hitbox, humanoid states, health, resetting, the void, R6 vs R15, step-up, sprinting and movement items (coils).

**Special parts (mechanics).** Any part that does something beyond being a plain solid, anchored block: kill bricks, lasers, rising lava, checkpoints, ice, conveyors, bounce pads, speed pads and slow zones, gravity zones, moving and spinning parts, pendulums, pushers, trusses and ladders, teleporters, seesaws and wobbly parts, disappearing and falling platforms, colour switches, buttons and doors, fake and invisible parts, dark sections, water and swimming, and more. `special_parts` is the overview. A jump layout built only from plain parts is not a special part: it goes in `02_obstacles`.

Every number must match `docs/roblox_foundations.txt` and `data/physics.json`; list the physics keys an entry depends on in `physics`.

Sections that matter most here: how_it_works, recognize, ai_perception, failures, game_changes. Special parts also fill `params.values` (the Roblox properties and numbers that define them; say "set per game" instead of inventing typical values).
