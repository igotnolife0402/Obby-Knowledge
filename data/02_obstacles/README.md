# 02 obstacles

Jump layouts built only from plain parts, with no special mechanics: long jumps (gaps), jumps up and down, wraparounds, stickouts, headhitters, corner jumps, hurdle jumps, zigzag jumps, tightropes and beams, mazes, precision jumps, chains of jumps and leaps of faith. If a layout depends on a special part (ice, a conveyor, a moving platform, a truss, a kill brick doing something unusual), the special part lives in `01_foundations` and the obstacle entry links to it.

The AI must be able to measure the layout and know whether and how it can make it, so every entry fills:

- `recognize` and `ai_perception`: how to spot it in the course and from screenshots
- `params.values`: the sizes that define it (gap length, wall width, stickout, ceiling height) and the default-physics limits
- `params.tiers`: how the main measure grows with difficulty, using the tier names in `data/tiers.json`, with sources
- `physics`: the keys of `data/physics.json` it depends on
- `requires`: the foundations and techniques to learn first
- `failures`: how players miss it and how to fix that

Techniques and glitches that get past an obstacle list it in their `counters`; the build adds the reverse as `countered_by`.
