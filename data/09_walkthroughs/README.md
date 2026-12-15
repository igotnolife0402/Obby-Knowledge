# 09 walkthroughs

Real, well-known towers broken down floor by floor (or section by section) into the named obstacles, special parts and techniques of the earlier categories, so an AI learns how real stages combine them. One entry per tower. Builds on everything before it, especially `obstacles`, `foundations` and `techniques`.

Sections that matter most here: how_it_works (layout overview: game, difficulty as the wiki states it, floor count), variants (one item per floor or section: what you face and which dataset ids it uses), failures (where players commonly die, only if the source says so) and ai_perception (what screenshots of the tower show, only if documented).

Fields that matter most in this category:

- `name`: the tower's real name; `aliases` only the official abbreviation the wiki shows.
- `requires`: every obstacle, foundation and technique id the walkthrough uses, so the AI learns those first.
- `sources`: the exact pages read. Floor detail only counts when a source states it; nothing is invented.
- `notes`: say plainly what is community-written (for example a user blog guide) and what the source leaves out.

`counters` is not used here; it belongs to techniques and glitches.
