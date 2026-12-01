---
applyTo: "frontend/**"
---

# Frontend rules

Read the matching section of `docs/SPEC.md` before building a screen (draw screen is section 9.1.1, live page is section 12).

- Vue 3 with `<script setup lang="ts">`, Pinia for state, Vue Router, Tailwind for styling. No `any`.
- All user-visible text goes through the translation layer (for example `t('draw.next')`). Never hardcode English strings in templates. English is the only language for now.
- API calls only through the `src/api/` module, never directly with `fetch` inside components or stores.
- Organizer screens and the public live screens are separate routes. Public screens must not render organizer controls, but the server is what enforces access, so never rely on hiding buttons.
- Live page: use Server-Sent Events with automatic reconnect, and fall back to polling `/api/public/live` every 5 seconds.
- Draw screen: the next pair is announced, then the wheel spins through the pool names and lands on the pool returned by `reveal-next`. The wheel skips pools that are full. The animation is cosmetic: never decide the result in the browser. Support Next, Auto, speed, pause, skip animation, and reveal all. Respect `prefers-reduced-motion` and the in-app reduced-motion setting. Sound is off by default.
- TV views are large and readable from a distance (big type, high contrast) and auto-rotate between standings, bracket, and next-up.
- Show the tiebreak reason on standings. Show clear warnings before destructive actions (unlock, redo draw, score edit that changes later matches).
- Add Vitest tests for stores and for any logic with branching. Keep components small.
