import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ApiError } from '../api/client'
import * as api from '../api/drawApi'
import type { DrawPool, DrawState, PairRef, RevealStep } from '../api/drawApi'
import type { TranslationKey } from '../i18n'

export type Speed = 'normal' | 'fast'

function statusOf(e: unknown): number | undefined {
  return e instanceof ApiError ? e.status : undefined
}

function clonePools(pools: DrawPool[]): DrawPool[] {
  return pools.map((p) => ({ ...p, members: [...p.members] }))
}

export const useDrawStore = defineStore('draw', () => {
  const divisionId = ref<number | null>(null)
  const state = ref<DrawState | null>(null)
  const announced = ref<PairRef | null>(null)
  const pending = ref<RevealStep | null>(null)
  const busy = ref(false)
  const errorKey = ref<TranslationKey | null>(null)
  const speed = ref<Speed>('normal')
  const reducedMotion = ref(false)

  const hasDraw = computed(() => state.value !== null && state.value.status !== 'discarded')
  const isLocked = computed(() => state.value?.status === 'locked')
  const isComplete = computed(
    () => !!state.value && state.value.totalPairs > 0 && state.value.revealedCount >= state.value.totalPairs,
  )
  const canReveal = computed(
    () => hasDraw.value && !busy.value && !pending.value && !isComplete.value && !isLocked.value,
  )

  function reset() {
    divisionId.value = null
    state.value = null
    announced.value = null
    pending.value = null
    busy.value = false
    errorKey.value = null
  }

  // Runs one server action at a time. A 409 means the draw changed under us, so reload it.
  async function guarded<T>(
    fn: () => Promise<T>,
    failKey: TranslationKey,
  ): Promise<T | null> {
    if (busy.value) return null
    busy.value = true
    errorKey.value = null
    try {
      return await fn()
    } catch (e) {
      const conflict = statusOf(e) === 409
      errorKey.value = conflict ? 'draw.error.conflict' : failKey
      if (conflict && divisionId.value !== null) {
        try {
          state.value = await api.getDraw(divisionId.value)
        } catch {
          // keep what we have
        }
      }
      return null
    } finally {
      busy.value = false
    }
  }

  async function load(id: number) {
    divisionId.value = id
    errorKey.value = null
    announced.value = null
    pending.value = null
    try {
      state.value = await api.getDraw(id)
    } catch (e) {
      if (statusOf(e) === 404) {
        state.value = null
      } else {
        errorKey.value = 'draw.error.load'
      }
    }
  }

  async function start() {
    const id = divisionId.value
    if (id === null) return
    const next = await guarded(() => api.startDraw(id), 'draw.error.start')
    if (next) state.value = next
  }

  // Asks the server for the next pair and pool. The result stays pending until the wheel
  // has landed, then commit() places the pair on screen.
  async function reveal(): Promise<RevealStep | null> {
    const id = divisionId.value
    if (id === null || !canReveal.value) return null
    const step = await guarded(() => api.revealNext(id), 'draw.error.reveal')
    if (step) {
      pending.value = step
      announced.value = step.pair
    }
    return step
  }

  function commit(step: RevealStep) {
    if (!state.value) return
    const pool = state.value.pools.find((p) => p.key === step.poolKey)
    if (pool && !pool.members.some((m) => m.id === step.pair.id)) pool.members.push(step.pair)
    state.value.revealedCount += 1
    pending.value = null
    announced.value = null
  }

  async function revealAll() {
    const id = divisionId.value
    if (id === null) return
    await guarded(async () => {
      state.value = await api.revealAll(id)
    }, 'draw.error.reveal')
    announced.value = null
    pending.value = null
  }

  async function restart() {
    const id = divisionId.value
    if (id === null) return
    await guarded(async () => {
      state.value = await api.restartDraw(id)
    }, 'draw.error.start')
    announced.value = null
    pending.value = null
  }

  async function lock() {
    const id = divisionId.value
    if (id === null) return
    const done = await guarded(() => api.lockDivision(id), 'draw.error.lock')
    if (done !== null && state.value) state.value = { ...state.value, status: 'locked' }
  }

  // Sends new pool membership to the server, then reloads. The server checks pool sizes.
  async function adjustWith(mutate: (pools: DrawPool[]) => boolean) {
    const id = divisionId.value
    if (id === null || !state.value) return
    const pools = clonePools(state.value.pools)
    if (!mutate(pools)) return
    await guarded(async () => {
      state.value = await api.adjustDraw(id, pools)
    }, 'draw.error.adjust')
  }

  function movePair(pairId: number, fromKey: string, toKey: string) {
    return adjustWith((pools) => {
      const from = pools.find((p) => p.key === fromKey)
      const to = pools.find((p) => p.key === toKey)
      const pair = from?.members.find((m) => m.id === pairId)
      if (!from || !to || !pair) return false
      from.members = from.members.filter((m) => m.id !== pairId)
      to.members.push(pair)
      return true
    })
  }

  function swapPairs(aId: number, aKey: string, bId: number, bKey: string) {
    return adjustWith((pools) => {
      const a = pools.find((p) => p.key === aKey)
      const b = pools.find((p) => p.key === bKey)
      const pairA = a?.members.find((m) => m.id === aId)
      const pairB = b?.members.find((m) => m.id === bId)
      if (!a || !b || !pairA || !pairB) return false
      a.members = a.members.map((m) => (m.id === aId ? pairB : m))
      b.members = b.members.map((m) => (m.id === bId ? pairA : m))
      return true
    })
  }

  return {
    state,
    announced,
    pending,
    busy,
    errorKey,
    speed,
    reducedMotion,
    hasDraw,
    isLocked,
    isComplete,
    canReveal,
    reset,
    load,
    start,
    reveal,
    commit,
    revealAll,
    restart,
    lock,
    movePair,
    swapPairs,
  }
})
