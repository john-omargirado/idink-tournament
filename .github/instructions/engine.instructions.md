---
applyTo: "backend/app/engine/**"
---

# Tournament engine rules

This folder holds the pure tournament logic. Read `docs/SPEC.md` sections 9 to 11 and 14 before changing anything here.

- Pure Python only. Never import FastAPI, SQLAlchemy, `app.models`, `app.services`, or `app.api`. No file, network, or database access.
- Inputs and outputs are plain dataclasses or typed dicts. The services layer converts to and from database rows.
- Be deterministic. Take a `random.Random` (or a seed) as a parameter. Never call `random.*` directly or read the clock. Pass the current time in if needed.
- Draw: fix pool sizes first (differ by at most 1, larger pools first), shuffle the pair order with the seed, then pick each pair's pool among pools with space left, weighted by remaining space. Every pair appears exactly once.
- Standings order: wins, head-to-head, point differential, points scored, then a stored random draw. Three-way or larger ties recompute head-to-head using only matches among the tied teams. Forfeits count for wins and losses but not for point differential or points scored. Respect the optional per-game differential cap.
- Bracket: cross-pool seeding from pool results, byes to the top seeds when the size is not a power of 2, optional third-place match. No play-in round.
- Scoring rule resolution: final, then specific round, then stage, then division default. Validate points to win, win by, and best of.
- Every function gets unit tests. Each item in the edge case catalog in `docs/SPEC.md` section 14 needs at least one test. Add property-style tests that run many random entry counts and results and check the structure is always valid (no pair twice, no match against itself, valid bracket feeds).
- Do not silently change tiebreak behavior. If a rule is unclear (especially uneven pool sizes), stop and ask.
