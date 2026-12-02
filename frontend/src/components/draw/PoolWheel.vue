<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'

interface WheelPool {
  key: string
  name: string
  full: boolean
}

interface SpinOptions {
  fast: boolean
  reduced: boolean
  forced: boolean
}

const props = defineProps<{ pools: WheelPool[]; label: string }>()

// The reel is the pool list repeated, so a spin can travel a long way and still land on
// a real tile. After each landing the strip is quietly reset to an early repeat.
const TILE = 168
const REPEATS = 8

const viewport = ref<HTMLElement | null>(null)
const strip = ref<HTMLElement | null>(null)
const landedKey = ref<string | null>(null)
const currentIndex = ref(0)
let running: Animation | null = null

const tiles = computed(() =>
  Array.from({ length: REPEATS }, (_, repeat) =>
    props.pools.map((p) => ({ ...p, id: `${repeat}-${p.key}` })),
  ).flat(),
)

function offsetFor(index: number): number {
  const width = viewport.value?.clientWidth ?? 0
  return width / 2 - TILE / 2 - index * TILE
}

function place(index: number) {
  if (strip.value) strip.value.style.transform = `translateX(${offsetFor(index)}px)`
}

async function spinTo(key: string, opts: SpinOptions): Promise<void> {
  const count = props.pools.length
  const target = props.pools.findIndex((p) => p.key === key)
  if (!strip.value || count === 0 || target < 0) return

  landedKey.value = null
  const from = count + currentIndex.value
  const to = (REPEATS - 2) * count + target

  if (!opts.reduced) {
    place(from)
    // A forced result (only one pool still open) gets a short spin. The result is
    // decided by the server, so the spin is only for show.
    const duration = opts.forced ? 900 : opts.fast ? 1400 : 3600
    running = strip.value.animate(
      [
        { transform: `translateX(${offsetFor(from)}px)` },
        { transform: `translateX(${offsetFor(to)}px)` },
      ],
      { duration, easing: 'cubic-bezier(0.1, 0.75, 0.15, 1)', fill: 'forwards' },
    )
    try {
      await running.finished
    } catch {
      // cancelled
    }
    running?.cancel()
    running = null
  }

  place(count + target)
  currentIndex.value = target
  landedKey.value = key
}

function finishNow() {
  running?.finish()
}

onMounted(() => place(props.pools.length))
watch(
  () => props.pools.length,
  () => nextTick(() => place(props.pools.length + currentIndex.value)),
)

defineExpose({ spinTo, finishNow })
</script>

<template>
  <div ref="viewport" class="wheel" role="img" :aria-label="label">
    <div ref="strip" class="strip">
      <div
        v-for="tile in tiles"
        :key="tile.id"
        class="tile"
        :class="{ full: tile.full, landed: landedKey === tile.key }"
        :style="{ width: TILE + 'px' }"
      >
        <span class="tile-name">{{ tile.name }}</span>
      </div>
    </div>
    <div class="marker" aria-hidden="true"></div>
  </div>
</template>

<style scoped>
.wheel {
  --court: var(--idink-navy);
  --court-deep: var(--idink-blue);
  --line: var(--idink-silver);
  --ball: var(--idink-orange);
  --landed: var(--idink-orange-light);
  position: relative;
  height: 9rem;
  overflow: hidden;
  border-radius: 0.75rem;
  background: var(--court);
  box-shadow: inset 0 0 0 3px var(--line);
}

/* Edge shading so the reel looks like it curves away from the centre. */
.wheel::before,
.wheel::after {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  width: 22%;
  z-index: 2;
  pointer-events: none;
}
.wheel::before {
  left: 0;
  background: linear-gradient(to right, var(--court-deep), transparent);
}
.wheel::after {
  right: 0;
  background: linear-gradient(to left, var(--court-deep), transparent);
}

.strip {
  display: flex;
  height: 100%;
  will-change: transform;
}

.tile {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--line);
  border-right: 3px solid rgba(244, 246, 241, 0.5);
}

.tile-name {
  font-size: 2rem;
  font-weight: 800;
  letter-spacing: 0.01em;
  transition:
    transform 0.25s ease,
    color 0.25s ease;
}

.tile.full {
  opacity: 0.35;
}

.tile.landed .tile-name {
  color: var(--landed);
  transform: scale(1.14);
}

/* Fixed centre line, like the net post: the pool under it is the result. */
.marker {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 50%;
  z-index: 3;
  border-left: 4px solid var(--ball);
  transform: translateX(-2px);
  pointer-events: none;
}
.marker::before {
  content: '';
  position: absolute;
  top: 6px;
  left: -10px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--ball);
  box-shadow: inset -3px -3px 0 color-mix(in srgb, var(--idink-navy) 20%, transparent);
}

@media (prefers-reduced-motion: reduce) {
  .tile-name {
    transition: none;
  }
}
</style>
