<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import PoolWheel from '../components/draw/PoolWheel.vue'
import PoolCard from '../components/draw/PoolCard.vue'
import { useDrawStore } from '../stores/drawStore'
import { getDivision, listDivisions, type Division } from '../api/setup'
import { ApiError } from '../api/client'
import { t } from '@/i18n'

const route = useRoute()
const store = useDrawStore()

const divisionId = computed(() => Number(route.params.divisionId))
const wheel = ref<InstanceType<typeof PoolWheel> | null>(null)
const autoRunning = ref(false)
const animating = ref(false)
const adjusting = ref(false)
const selectedPair = ref<{ id: number; fromKey: string } | null>(null)
const highlightKey = ref<string | null>(null)
const nextDivision = ref<Division | null>(null)
const navigationError = ref('')
const soundEnabled = ref(false)
const soundError = ref(false)
let audioContext: AudioContext | null = null

const osReducedMotion =
  typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const reduced = computed(() => store.reducedMotion || osReducedMotion)

const pools = computed(() => store.state?.pools ?? [])

// Full pools are dimmed on the wheel. During a reveal the server says which pools had space.
const wheelPools = computed(() => {
  const open = store.pending ? new Set(store.pending.openPoolKeys) : null
  return pools.value.map((p) => ({
    key: p.key,
    name: p.name,
    full: open ? !open.has(p.key) : p.members.length >= p.size,
  }))
})

const progress = computed(() => ({
  done: store.state?.revealedCount ?? 0,
  total: store.state?.totalPairs ?? 0,
}))

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

async function doNext(): Promise<boolean> {
  const step = await store.reveal()
  if (!step) return false
  animating.value = true
  await wheel.value?.spinTo(step.poolKey, {
    fast: store.speed === 'fast',
    reduced: reduced.value,
    forced: step.openPoolKeys.length <= 1,
  })
  playDrawSound()
  store.commit(step)
  highlightKey.value = step.poolKey
  animating.value = false
  return true
}

async function toggleAuto() {
  if (autoRunning.value) {
    autoRunning.value = false
    return
  }
  autoRunning.value = true
  while (autoRunning.value && store.canReveal) {
    const ok = await doNext()
    if (!ok) break
    if (autoRunning.value) await sleep(store.speed === 'fast' ? 300 : 1000)
  }
  autoRunning.value = false
}

async function revealAll() {
  autoRunning.value = false
  highlightKey.value = null
  await store.revealAll()
}

async function loadDivisionNavigation(id: number): Promise<void> {
  navigationError.value = ''
  nextDivision.value = null
  try {
    const current = await getDivision(id)
    const divisions = await listDivisions(current.tournament_id)
    const drawDivisions = divisions
      .filter((division) => division.format === 'pools_knockout')
      .sort((a, b) => a.priority - b.priority || a.id - b.id)
    const currentIndex = drawDivisions.findIndex((division) => division.id === id)
    nextDivision.value = currentIndex >= 0 ? drawDivisions[currentIndex + 1] ?? null : null
  } catch (reason) {
    navigationError.value =
      reason instanceof ApiError
        ? reason.message
        : String(reason)
  }
}

function toggleSound(event: Event): void {
  soundError.value = false
  const enabled = (event.target as HTMLInputElement).checked
  if (!enabled) {
    soundEnabled.value = false
    closeAudioContext()
    return
  }
  if (!window.AudioContext) {
    soundError.value = true
    return
  }
  audioContext ??= new window.AudioContext()
  soundEnabled.value = true
  void audioContext.resume().catch(() => {
    soundEnabled.value = false
    soundError.value = true
  })
}

function playDrawSound(): void {
  if (!soundEnabled.value || !audioContext) return
  const oscillator = audioContext.createOscillator()
  const gain = audioContext.createGain()
  oscillator.frequency.value = 660
  gain.gain.setValueAtTime(0.08, audioContext.currentTime)
  gain.gain.exponentialRampToValueAtTime(0.001, audioContext.currentTime + 0.16)
  oscillator.connect(gain)
  gain.connect(audioContext.destination)
  oscillator.start()
  oscillator.stop(audioContext.currentTime + 0.16)
}

function closeAudioContext(): void {
  const context = audioContext
  audioContext = null
  if (context) {
    void context.close().catch((reason: unknown) => {
      console.error(reason)
    })
  }
}

async function lock() {
  if (window.confirm(t('draw.confirm.lock'))) await store.lock()
}

async function redo() {
  if (!window.confirm(t('draw.confirm.redo'))) return
  autoRunning.value = false
  adjusting.value = false
  highlightKey.value = null
  await store.restart()
}

function toggleAdjust() {
  adjusting.value = !adjusting.value
  selectedPair.value = null
}

function onPickPair(poolKey: string, pairId: number) {
  if (!adjusting.value) return
  const selected = selectedPair.value
  if (!selected) {
    selectedPair.value = { id: pairId, fromKey: poolKey }
    return
  }
  if (selected.id === pairId) {
    selectedPair.value = null
    return
  }
  if (selected.fromKey !== poolKey) {
    void store.swapPairs(selected.id, selected.fromKey, pairId, poolKey)
  }
  selectedPair.value = null
}

function onPickPool(poolKey: string) {
  const selected = selectedPair.value
  if (!adjusting.value || !selected || selected.fromKey === poolKey) return
  void store.movePair(selected.id, selected.fromKey, poolKey)
  selectedPair.value = null
}

onMounted(() => {
  void store.load(divisionId.value)
  void loadDivisionNavigation(divisionId.value)
})
watch(divisionId, (id) => {
  autoRunning.value = false
  store.reset()
  void store.load(id)
  void loadDivisionNavigation(id)
})
onBeforeUnmount(() => {
  autoRunning.value = false
  closeAudioContext()
})
</script>

<template>
  <main class="mx-auto max-w-6xl space-y-6 p-4">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 class="text-2xl font-semibold">{{ t('draw.title') }}</h1>
        <p v-if="store.hasDraw" class="text-sm opacity-70">
          {{ t('draw.progress', progress) }}
        </p>
      </div>
      <label class="flex items-center gap-2 text-sm">
        <input v-model="store.reducedMotion" type="checkbox" />
        {{ t('draw.reducedMotion') }}
      </label>
      <label class="flex items-center gap-2 text-sm">
        <input type="checkbox" :checked="soundEnabled" @change="toggleSound" />
        {{ t('draw.sound') }}
      </label>
    </header>

    <p v-if="navigationError" role="alert" class="notice-error">
      {{ t('draw.error.navigation') }} {{ navigationError }}
    </p>
    <p v-if="soundError" role="alert" class="notice-error">
      {{ t('draw.error.sound') }}
    </p>
    <p
      v-if="store.errorKey"
      role="alert"
      class="notice-error"
    >
      {{ t(store.errorKey) }}
    </p>

    <section v-if="!store.hasDraw" class="card card-empty space-y-4">
      <p>{{ t('draw.empty') }}</p>
      <button
        type="button"
        class="btn btn-primary"
        :disabled="store.busy"
        @click="store.start()"
      >
        {{ t('draw.start') }}
      </button>
    </section>

    <template v-else>
      <section class="space-y-4" aria-live="polite">
        <div class="min-h-[4.5rem]">
          <template v-if="store.announced">
            <p class="text-sm opacity-70">{{ t('draw.upNext') }}</p>
            <p class="text-3xl font-bold">{{ store.announced.name }}</p>
          </template>
          <p v-else-if="store.isLocked" class="pt-2 text-lg">{{ t('draw.locked') }}</p>
          <p v-else-if="store.isComplete" class="pt-2 text-lg">{{ t('draw.complete') }}</p>
          <p v-else class="pt-2 text-lg opacity-80">{{ t('draw.waiting') }}</p>
        </div>

        <PoolWheel ref="wheel" :pools="wheelPools" :label="t('draw.wheel.label')" />
      </section>

      <section v-if="!store.isLocked" class="flex flex-wrap items-center gap-3">
        <template v-if="!store.isComplete">
          <button
            type="button"
            class="btn btn-accent"
            :disabled="!store.canReveal || autoRunning || animating"
            @click="doNext()"
          >
            {{ t('draw.next') }}
          </button>
          <button
            type="button"
            class="btn btn-outline"
            :disabled="!autoRunning && !store.canReveal"
            @click="toggleAuto()"
          >
            {{ autoRunning ? t('draw.pause') : t('draw.auto') }}
          </button>
          <div class="segmented-control" role="group">
            <button
              type="button"
              class="btn btn-toggle"
              :aria-pressed="store.speed === 'normal'"
              @click="store.speed = 'normal'"
            >
              {{ t('draw.speed.normal') }}
            </button>
            <button
              type="button"
              class="btn btn-toggle"
              :aria-pressed="store.speed === 'fast'"
              @click="store.speed = 'fast'"
            >
              {{ t('draw.speed.fast') }}
            </button>
          </div>
          <button
            type="button"
            class="btn btn-outline"
            :disabled="!animating"
            @click="wheel?.finishNow()"
          >
            {{ t('draw.skip') }}
          </button>
          <button
            type="button"
            class="btn btn-outline"
            :disabled="animating || store.busy"
            @click="revealAll()"
          >
            {{ t('draw.revealAll') }}
          </button>
        </template>

        <template v-else>
          <button
            type="button"
            class="btn btn-primary"
            :disabled="store.busy"
            @click="lock()"
          >
            {{ t('draw.lock') }}
          </button>
          <button
            type="button"
            class="btn btn-outline"
            :disabled="store.busy"
            @click="toggleAdjust()"
          >
            {{ adjusting ? t('draw.adjustDone') : t('draw.adjust') }}
          </button>
          <button
            type="button"
            class="btn btn-danger"
            :disabled="store.busy"
            @click="redo()"
          >
            {{ t('draw.redo') }}
          </button>
        </template>
      </section>

      <RouterLink
        v-if="store.isComplete && nextDivision"
        class="btn btn-outline inline-block"
        :to="`/divisions/${nextDivision.id}/draw`"
      >
        {{ t('draw.nextDivision', { name: nextDivision.name }) }}
      </RouterLink>

      <p v-if="adjusting" class="text-sm opacity-80">{{ t('draw.adjustHint') }}</p>

      <section class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <PoolCard
          v-for="pool in pools"
          :key="pool.key"
          :pool="pool"
          :highlighted="highlightKey === pool.key"
          :adjusting="adjusting"
          :selected-pair-id="selectedPair?.id ?? null"
          @pick-pair="onPickPair"
          @pick-pool="onPickPool"
        />
      </section>
    </template>
  </main>
</template>
