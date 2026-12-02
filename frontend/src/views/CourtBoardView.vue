<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import {
  assignMatchToCourt,
  assignNextMatch,
  getCourtStatus,
  getScheduleEstimate,
  getScheduleQueue,
  setCourtAvailability,
  startMatch,
  type CourtState,
  type CourtStatus,
  type ScheduleEstimate,
  type ScheduleQueueItem,
  type WaitingReason,
} from '@/api/scheduling'
import { t, type TranslationKey } from '@/i18n'

const waitingReasonKeys: Record<WaitingReason, TranslationKey> = {
  assigned: 'schedule.reason.assigned',
  court_busy: 'schedule.reason.court_busy',
  player_busy: 'schedule.reason.player_busy',
  player_resting: 'schedule.reason.player_resting',
}
const courtStateKeys: Record<CourtState, TranslationKey> = {
  unavailable: 'schedule.courtState.unavailable',
  available: 'schedule.courtState.available',
  changeover: 'schedule.courtState.changeover',
  assigned: 'schedule.courtState.assigned',
  in_progress: 'schedule.courtState.in_progress',
}

const route = useRoute()
const tournamentId = computed(() => Number(route.params.id))
const courts = ref<CourtStatus[]>([])
const queue = ref<ScheduleQueueItem[]>([])
const estimate = ref<ScheduleEstimate | null>(null)
const selectedCourtId = ref<number | ''>('')
const manualCourtIds = reactive<Record<number, number | ''>>({})
const busy = ref(false)
const error = ref('')
const canAssign = computed(() => queue.value.some((item) => item.can_assign))
const availableCourts = computed(() =>
  courts.value.filter((court) => court.is_available && court.state === 'available'),
)

onMounted(() => void load())
watch(tournamentId, () => void load())

async function load(): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    const [queueResult, courtResult, estimateResult] = await Promise.all([
      getScheduleQueue(tournamentId.value),
      getCourtStatus(tournamentId.value),
      getScheduleEstimate(tournamentId.value),
    ])
    queue.value = queueResult.items
    courts.value = courtResult
    estimate.value = estimateResult
    const availableIds = new Set(
      courtResult
        .filter((court) => court.is_available && court.state === 'available')
        .map((court) => court.id),
    )
    if (selectedCourtId.value !== '' && !availableIds.has(selectedCourtId.value)) {
      selectedCourtId.value = ''
    }
    for (const item of queueResult.items) {
      manualCourtIds[item.match.id] ??= ''
      const manualCourtId = manualCourtIds[item.match.id]
      if (
        manualCourtId !== undefined &&
        manualCourtId !== '' &&
        !availableIds.has(manualCourtId)
      ) {
        manualCourtIds[item.match.id] = ''
      }
    }
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

async function assignNext(): Promise<void> {
  await perform(async () => {
    const courtId =
      selectedCourtId.value === '' ? undefined : Number(selectedCourtId.value)
    await assignNextMatch(tournamentId.value, courtId)
  })
}

async function assignManually(item: ScheduleQueueItem): Promise<void> {
  const courtId = manualCourtIds[item.match.id]
  if (courtId === undefined || courtId === '') return
  await perform(() => assignMatchToCourt(item.match.id, Number(courtId)))
}

async function beginMatch(court: CourtStatus): Promise<void> {
  const match = court.match
  if (!match) return
  await perform(() => startMatch(match.id, court.id))
}

async function toggleCourt(court: CourtStatus): Promise<void> {
  await perform(() => setCourtAvailability(court.id, !court.is_available))
}

async function perform(action: () => Promise<unknown>): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    await action()
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

function messageOf(reason: unknown): string {
  return reason instanceof ApiError ? reason.message : String(reason)
}

function matchName(item: ScheduleQueueItem): string {
  return `${item.match.entry_a_name ?? t('schedule.unknownPair')} vs ${
    item.match.entry_b_name ?? t('schedule.unknownPair')
  }`
}

function matchStatusName(item: ScheduleQueueItem): string {
  if (item.waiting_reason) return t(waitingReasonKeys[item.waiting_reason])
  return t('schedule.reason.ready')
}

function formatTime(value: string | null): string {
  if (!value) return ''
  return new Intl.DateTimeFormat(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value))
}
</script>

<template>
  <div class="space-y-6">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <RouterLink class="underline" :to="`/tournaments/${tournamentId}`">
          {{ t('schedule.backToTournament') }}
        </RouterLink>
        <h1 class="mt-3 text-3xl font-semibold">{{ t('schedule.title') }}</h1>
      </div>
      <button type="button" class="btn btn-outline" :disabled="busy" @click="load">
        {{ t('schedule.refresh') }}
      </button>
    </header>

    <p v-if="error" role="alert" class="notice-error">{{ error }}</p>
    <p v-if="busy" class="text-muted">{{ t('common.loading') }}</p>

    <section v-if="estimate" class="card p-5" aria-live="polite">
      <h2 class="text-xl font-semibold">{{ t('schedule.estimate') }}</h2>
      <p v-if="estimate.estimated_finish_at" class="mt-2">
        {{ t('schedule.finishAt', { time: formatTime(estimate.estimated_finish_at) }) }}
      </p>
      <p v-else class="mt-2">{{ t('schedule.noEstimate') }}</p>
      <p v-if="estimate.exceeds_closing_time" role="alert" class="notice-warning mt-3">
        {{ t('schedule.closingWarning', { time: estimate.closing_time ?? '' }) }}
      </p>
    </section>

    <section class="card space-y-4 p-5">
      <div class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 class="text-xl font-semibold">{{ t('schedule.courts') }}</h2>
          <p class="text-sm text-muted">
            {{ t('schedule.availableCourtCount', { count: availableCourts.length }) }}
          </p>
        </div>
        <div class="flex flex-wrap items-end gap-2">
          <label class="grid gap-1">
            <span>{{ t('schedule.assignCourt') }}</span>
            <select v-model="selectedCourtId" class="rounded border p-2">
              <option value="">{{ t('schedule.anyAvailableCourt') }}</option>
              <option v-for="court in availableCourts" :key="court.id" :value="court.id">
                {{ court.name }}
              </option>
            </select>
          </label>
          <button
            type="button"
            class="btn btn-primary"
            :disabled="busy || !canAssign"
            @click="assignNext"
          >
            {{ t('schedule.assignNext') }}
          </button>
        </div>
      </div>

      <div class="grid gap-4 md:grid-cols-3">
        <article v-for="court in courts" :key="court.id" class="rounded border p-4">
          <div class="flex items-start justify-between gap-3">
            <div>
              <h3 class="text-lg font-semibold">{{ court.name }}</h3>
              <p>{{ t(courtStateKeys[court.state]) }}</p>
            </div>
            <button
              type="button"
              class="btn btn-outline"
              :disabled="busy"
              @click="toggleCourt(court)"
            >
              {{
                court.is_available
                  ? t('schedule.markUnavailable')
                  : t('schedule.markAvailable')
              }}
            </button>
          </div>
          <template v-if="court.match">
            <p class="mt-3 font-medium">
              {{ court.match.entry_a_name ?? t('schedule.unknownPair') }}
              vs
              {{ court.match.entry_b_name ?? t('schedule.unknownPair') }}
            </p>
            <p v-if="court.available_at" class="mt-1 text-sm text-muted">
              {{ t('schedule.availableAt', { time: formatTime(court.available_at) }) }}
            </p>
            <button
              v-if="court.state === 'assigned'"
              type="button"
              class="btn btn-accent mt-3"
              :disabled="busy"
              @click="beginMatch(court)"
            >
              {{ t('schedule.startMatch') }}
            </button>
          </template>
        </article>
      </div>
    </section>

    <section class="card space-y-4 p-5">
      <h2 class="text-xl font-semibold">{{ t('schedule.queue') }}</h2>
      <p v-if="!queue.length" class="text-muted">{{ t('schedule.queueEmpty') }}</p>
      <ol v-else class="space-y-3">
        <li
          v-for="(item, index) in queue"
          :key="item.match.id"
          class="flex flex-wrap items-center justify-between gap-3 rounded border p-3"
        >
          <div>
            <p class="font-semibold">
              {{ index + 1 }}. {{ item.division_name }}: {{ matchName(item) }}
            </p>
            <p class="text-sm text-muted">{{ matchStatusName(item) }}</p>
            <p v-if="item.blocked_player_name" class="text-sm text-muted">
              {{ t('schedule.blockedPlayer', { name: item.blocked_player_name }) }}
            </p>
            <p v-if="item.available_at" class="text-sm text-muted">
              {{ t('schedule.availableAt', { time: formatTime(item.available_at) }) }}
            </p>
          </div>
          <div
            v-if="item.can_assign || item.waiting_reason === 'assigned'"
            class="flex items-end gap-2"
          >
            <label class="grid gap-1">
              <span>{{ t('schedule.manualCourt') }}</span>
              <select
                v-model="manualCourtIds[item.match.id]"
                class="rounded border p-2"
                :disabled="busy"
              >
                <option value="">{{ t('schedule.selectCourt') }}</option>
                <option v-for="court in availableCourts" :key="court.id" :value="court.id">
                  {{ court.name }}
                </option>
              </select>
            </label>
            <button
              type="button"
              class="btn btn-outline"
              :disabled="busy || manualCourtIds[item.match.id] === ''"
              @click="assignManually(item)"
            >
              {{ t('schedule.assign') }}
            </button>
          </div>
        </li>
      </ol>
    </section>
  </div>
</template>
