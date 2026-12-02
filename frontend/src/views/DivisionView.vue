<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import {
  editMatchScore,
  forfeitMatch,
  generateKnockout,
  getBracket,
  getDivisionMatches,
  getPools,
  getStandings,
  lockDivision,
  previewScoreEdit,
  retireMatch,
  scoreMatch,
  unlockDivision,
  withdrawEntry,
  type Match,
  type MatchStage,
  type MatchStatus,
  type ScoreEditPreview,
  type ScoreGame,
  type Standing,
} from '@/api/matches'
import { listEntries, getDivision, type Division, type PairEntry } from '@/api/setup'
import type { TranslationKey } from '@/i18n'
import { t } from '@/i18n'

interface ScoreLine {
  a: number | null | ''
  b: number | null | ''
}

interface PendingEdit {
  matchId: number
  games: ScoreGame[]
  affected: ScoreEditPreview['affected_matches']
}

const route = useRoute()
const divisionId = computed(() => Number(route.params.divisionId))
const division = ref<Division | null>(null)
const entries = ref<PairEntry[]>([])
const pools = ref<Awaited<ReturnType<typeof getPools>>>([])
const standings = ref<Standing[]>([])
const matches = ref<Match[]>([])
const bracket = ref<Match[]>([])
const scoreForms = reactive<Record<number, ScoreLine[]>>({})
const forfeitingEntries = reactive<Record<number, number | ''>>({})
const retiringEntries = reactive<Record<number, number | ''>>({})
const pendingEdit = ref<PendingEdit | null>(null)
const busy = ref(false)
const activeFormMatchId = ref<number | null>(null)
const error = ref('')
const notice = ref('')

const groupedStandings = computed(() => {
  if (pools.value.length) {
    return pools.value.map((pool) => ({
      id: pool.id,
      name: pool.name,
      rows: standings.value.filter((row) => row.pool_id === pool.id),
    }))
  }
  return standings.value.length
    ? [{ id: 0, name: t('division.standings'), rows: standings.value }]
    : []
})

const stageKeys: Record<MatchStage, TranslationKey> = {
  pool: 'division.stage.pool',
  knockout: 'division.stage.knockout',
  third_place: 'division.stage.thirdPlace',
}
const statusKeys: Record<MatchStatus, TranslationKey> = {
  pending: 'division.status.pending',
  ready: 'division.status.ready',
  in_progress: 'division.status.inProgress',
  completed: 'division.status.completed',
  forfeited: 'division.status.forfeited',
}
const divisionStatusKeys: Record<string, TranslationKey> = {
  setup: 'division.status.setup',
  locked: 'division.status.locked',
  pool_play: 'division.status.pool_play',
  knockout: 'division.status.knockout',
  completed: 'division.status.completed',
}
const entryStatusKeys: Record<string, TranslationKey> = {
  active: 'division.status.active',
  withdrawn: 'division.status.withdrawn',
}

onMounted(() => void load())

async function load(): Promise<void> {
  busy.value = true
  error.value = ''
  notice.value = ''
  pendingEdit.value = null
  try {
    const currentDivision = await getDivision(divisionId.value)
    const [pairEntries, poolList, standingRows, matchList, bracketMatches] =
      await Promise.all([
        listEntries(divisionId.value),
        getPools(divisionId.value),
        getStandings(divisionId.value),
        getDivisionMatches(divisionId.value),
        getBracket(divisionId.value),
      ])
    division.value = currentDivision
    entries.value = pairEntries
    pools.value = poolList
    standings.value = standingRows
    matches.value = matchList
    bracket.value = bracketMatches
    for (const match of matchList) {
      forfeitingEntries[match.id] ??= match.entry_a_id ?? ''
      retiringEntries[match.id] ??= match.entry_a_id ?? ''
    }
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

function openScoreForm(match: Match): void {
  activeFormMatchId.value = match.id
  scoreForms[match.id] = match.games.length
    ? match.games.map((game) => ({ a: game.a, b: game.b }))
    : [{ a: null, b: null }]
}

function addGame(matchId: number): void {
  const games = scoreForms[matchId]
  if (games && games.length < 3) games.push({ a: null, b: null })
}

function removeGame(matchId: number, index: number): void {
  const games = scoreForms[matchId]
  if (games && games.length > 1) games.splice(index, 1)
}

function parsedGames(matchId: number, allowEmpty = false): ScoreGame[] | null {
  const lines = scoreForms[matchId] ?? []
  const isBlank = (value: ScoreLine['a']) => value === null || value === ''
  if (allowEmpty && lines.every((line) => isBlank(line.a) && isBlank(line.b))) return []
  if (!lines.length) return null
  const games: ScoreGame[] = []
  for (const line of lines) {
    if (
      typeof line.a !== 'number' ||
      typeof line.b !== 'number' ||
      !Number.isInteger(line.a) ||
      !Number.isInteger(line.b) ||
      line.a < 0 ||
      line.a > 99 ||
      line.b < 0 ||
      line.b > 99
    ) {
      return null
    }
    games.push({ a: line.a, b: line.b })
  }
  return games
}

async function saveScore(match: Match): Promise<void> {
  const games = parsedGames(match.id)
  if (!games) {
    error.value = t('division.scoreRequired')
    return
  }
  busy.value = true
  error.value = ''
  try {
    if (match.status === 'completed' || match.status === 'forfeited') {
      const preview = await previewScoreEdit(match.id, games)
      if (preview.affected_matches.length) {
        pendingEdit.value = {
          matchId: match.id,
          games,
          affected: preview.affected_matches,
        }
        return
      }
      await editMatchScore(match.id, games, false)
    } else {
      await scoreMatch(match.id, games)
    }
    activeFormMatchId.value = null
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

async function confirmScoreEdit(): Promise<void> {
  const edit = pendingEdit.value
  if (!edit) return
  busy.value = true
  error.value = ''
  try {
    await editMatchScore(edit.matchId, edit.games, true)
    pendingEdit.value = null
    activeFormMatchId.value = null
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

async function recordForfeit(match: Match): Promise<void> {
  const entryId = forfeitingEntries[match.id]
  if (entryId === undefined || entryId === '') return
  if (!window.confirm(t('division.confirm.forfeit'))) return
  await perform(async () => {
    await forfeitMatch(match.id, Number(entryId))
  })
}

async function recordRetirement(match: Match): Promise<void> {
  const entryId = retiringEntries[match.id]
  if (entryId === undefined || entryId === '') return
  const games = parsedGames(match.id, true)
  if (!games) {
    error.value = t('division.scoreRequired')
    return
  }
  if (games.length > 2) {
    error.value = t('division.retirementMaxGames')
    return
  }
  if (!window.confirm(t('division.confirm.retire'))) return
  await perform(async () => {
    await retireMatch(match.id, Number(entryId), games)
  })
}

async function withdraw(entry: PairEntry): Promise<void> {
  if (!window.confirm(t('division.confirm.withdraw', { name: entry.display_name }))) return
  await perform(() => withdrawEntry(entry.id))
}

async function lockRoundRobin(): Promise<void> {
  if (!division.value) return
  if (!window.confirm(t('division.confirm.lock'))) return
  await perform(() => lockDivision(division.value!.id))
}

async function makeBracket(): Promise<void> {
  if (!division.value) return
  await perform(() => generateKnockout(division.value!.id))
}

async function unlock(): Promise<void> {
  if (!division.value || !window.confirm(t('division.confirm.unlock'))) return
  await perform(() => unlockDivision(division.value!.id))
}

async function perform(action: () => Promise<unknown>): Promise<void> {
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await action()
    await load()
    notice.value = t('division.saved')
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

function matchName(match: Match): string {
  return `${match.entry_a_name ?? t('division.unknownPair')} vs ${
    match.entry_b_name ?? t('division.unknownPair')
  }`
}

function messageOf(reason: unknown): string {
  return reason instanceof ApiError ? reason.message : String(reason)
}

const poolMatches = computed(() => matches.value.filter((match) => match.stage === 'pool'))
const canGenerateBracket = computed(
  () =>
    division.value?.format === 'pools_knockout' &&
    ['locked', 'pool_play'].includes(division.value.status) &&
    poolMatches.value.length > 0 &&
    poolMatches.value.every((match) =>
      ['completed', 'forfeited'].includes(match.status),
    ) &&
    bracket.value.length === 0,
)
</script>

<template>
  <main class="mx-auto max-w-6xl space-y-6 p-4">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <RouterLink class="underline" :to="`/tournaments/${division?.tournament_id ?? ''}`">
          {{ t('division.backToTournament') }}
        </RouterLink>
        <h1 class="mt-3 text-3xl font-semibold">
          {{ division?.name ?? t('division.title') }}
        </h1>
        <p v-if="division" class="text-sm text-muted">
          {{ t('division.statusLabel') }}:
          {{ t(divisionStatusKeys[division.status] ?? 'division.status.unknown') }}
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <RouterLink
          v-if="division?.format === 'pools_knockout'"
          class="btn btn-outline"
          :to="`/divisions/${division.id}/draw`"
        >
          {{ t('draw.title') }}
        </RouterLink>
        <button type="button" class="btn btn-outline" :disabled="busy" @click="load">
          {{ t('division.refresh') }}
        </button>
      </div>
    </header>

    <p v-if="error" role="alert" class="notice-error">{{ error }}</p>
    <p v-if="notice" role="status" class="notice-success">{{ notice }}</p>
    <p v-if="busy" class="text-muted">{{ t('common.loading') }}</p>

    <section v-if="division" class="card flex flex-wrap items-center gap-3 p-5">
      <button
        v-if="division.status === 'setup' && division.format === 'round_robin'"
        type="button"
        class="btn btn-primary"
        :disabled="busy || entries.length < 2"
        @click="lockRoundRobin"
      >
        {{ t('division.lockRoundRobin') }}
      </button>
      <button
        v-if="division.status === 'locked'"
        type="button"
        class="btn btn-danger"
        :disabled="busy"
        @click="unlock"
      >
        {{ t('division.unlock') }}
      </button>
      <button
        v-if="canGenerateBracket"
        type="button"
        class="btn btn-primary"
        :disabled="busy"
        @click="makeBracket"
      >
        {{ t('division.generateBracket') }}
      </button>
    </section>

    <section v-if="pools.length" class="space-y-3">
      <h2 class="text-2xl font-semibold">{{ t('division.pools') }}</h2>
      <div class="grid gap-4 md:grid-cols-2">
        <article v-for="pool in pools" :key="pool.id" class="card p-5">
          <h3 class="text-xl font-semibold">{{ pool.name }}</h3>
          <ol class="mt-3 list-inside list-decimal space-y-1">
            <li v-for="entry in pool.entries" :key="entry.id">{{ entry.display_name }}</li>
          </ol>
        </article>
      </div>
    </section>

    <section class="space-y-3">
      <h2 class="text-2xl font-semibold">{{ t('division.standings') }}</h2>
      <p v-if="!groupedStandings.length" class="card card-empty text-muted">
        {{ t('division.noStandings') }}
      </p>
      <div v-for="group in groupedStandings" :key="group.id" class="card overflow-x-auto p-5">
        <h3 class="mb-3 text-xl font-semibold">{{ group.name }}</h3>
        <table class="w-full min-w-[42rem] text-left">
          <thead>
            <tr>
              <th class="p-2">{{ t('division.rank') }}</th>
              <th class="p-2">{{ t('division.pair') }}</th>
              <th class="p-2">{{ t('division.record') }}</th>
              <th class="p-2">{{ t('division.points') }}</th>
              <th class="p-2">{{ t('division.tiebreak') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in group.rows" :key="row.entry_id" class="border-t">
              <td class="p-2">{{ row.position }}</td>
              <td class="p-2">{{ row.display_name }}</td>
              <td class="p-2">{{ row.wins }}-{{ row.losses }}</td>
              <td class="p-2">{{ row.point_differential }} / {{ row.points_scored }}</td>
              <td class="p-2">{{ row.tiebreak_reason }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="division?.format === 'pools_knockout'" class="space-y-3">
      <h2 class="text-2xl font-semibold">{{ t('division.bracket') }}</h2>
      <p v-if="!bracket.length" class="card card-empty text-muted">
        {{ t('division.noBracket') }}
      </p>
      <div v-else class="grid gap-3">
        <article v-for="match in bracket" :key="match.id" class="card p-4">
          <p class="font-semibold">
            {{ t(stageKeys[match.stage]) }} · {{ t('division.round') }} {{ match.round_number }}
          </p>
          <p>{{ matchName(match) }}</p>
          <p class="text-sm text-muted">{{ t(statusKeys[match.status]) }}</p>
          <p v-if="match.is_bye" class="text-sm">{{ t('division.bye') }}</p>
          <p v-if="match.games.length" class="text-sm">
            {{ match.games.map((game) => `${game.a}-${game.b}`).join(', ') }}
          </p>
        </article>
      </div>
    </section>

    <section class="space-y-3">
      <h2 class="text-2xl font-semibold">{{ t('division.matches') }}</h2>
      <p v-if="!matches.length" class="card card-empty text-muted">
        {{ t('division.noMatches') }}
      </p>
      <article v-for="match in matches" :key="match.id" class="card space-y-3 p-5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="font-semibold">
              {{ t(stageKeys[match.stage]) }} · {{ t('division.round') }} {{ match.round_number }}
              · {{ matchName(match) }}
            </p>
            <p class="text-sm text-muted">{{ t(statusKeys[match.status]) }}</p>
            <p v-if="match.games.length" class="text-sm">
              {{ match.games.map((game) => `${game.a}-${game.b}`).join(', ') }}
            </p>
          </div>
          <button
            v-if="['ready', 'in_progress', 'completed', 'forfeited'].includes(match.status) && !match.is_bye"
            type="button"
            class="btn btn-outline"
            :disabled="busy"
            @click="openScoreForm(match)"
          >
            {{
              match.status === 'completed' || match.status === 'forfeited'
                ? t('division.editScore')
                : t('division.enterScore')
            }}
          </button>
        </div>

        <div v-if="activeFormMatchId === match.id" class="space-y-3 rounded border p-4">
          <h3 class="font-semibold">{{ t('division.gameScores') }}</h3>
          <div
            v-for="(game, index) in scoreForms[match.id] ?? []"
            :key="index"
            class="flex flex-wrap items-center gap-2"
          >
            <span>{{ t('division.game') }} {{ index + 1 }}</span>
            <label class="sr-only" :for="`score-${match.id}-${index}-a`">
              {{ t('division.scoreA') }}
            </label>
            <input
              :id="`score-${match.id}-${index}-a`"
              v-model.number="game.a"
              type="number"
              min="0"
              max="99"
              class="w-20 rounded border p-2"
            />
            <span>-</span>
            <label class="sr-only" :for="`score-${match.id}-${index}-b`">
              {{ t('division.scoreB') }}
            </label>
            <input
              :id="`score-${match.id}-${index}-b`"
              v-model.number="game.b"
              type="number"
              min="0"
              max="99"
              class="w-20 rounded border p-2"
            />
            <button
              v-if="scoreForms[match.id]?.length > 1"
              type="button"
              class="btn btn-outline"
              :disabled="busy"
              @click="removeGame(match.id, index)"
            >
              {{ t('division.removeGame') }}
            </button>
          </div>
          <button
            v-if="(scoreForms[match.id]?.length ?? 0) < 3"
            type="button"
            class="btn btn-outline"
            :disabled="busy"
            @click="addGame(match.id)"
          >
            {{ t('division.addGame') }}
          </button>
          <div class="flex flex-wrap gap-2">
            <button type="button" class="btn btn-primary" :disabled="busy" @click="saveScore(match)">
              {{ t('common.save') }}
            </button>
            <template v-if="match.status === 'ready'">
              <select v-model="forfeitingEntries[match.id]" class="rounded border p-2">
                <option v-if="match.entry_a_id" :value="match.entry_a_id">
                  {{ t('division.forfeitPair', { name: match.entry_a_name ?? '' }) }}
                </option>
                <option v-if="match.entry_b_id" :value="match.entry_b_id">
                  {{ t('division.forfeitPair', { name: match.entry_b_name ?? '' }) }}
                </option>
              </select>
              <button
                type="button"
                class="btn btn-danger"
                :disabled="busy"
                @click="recordForfeit(match)"
              >
                {{ t('division.recordForfeit') }}
              </button>
            </template>
            <template v-if="match.status === 'ready' || match.status === 'in_progress'">
              <select v-model="retiringEntries[match.id]" class="rounded border p-2">
                <option v-if="match.entry_a_id" :value="match.entry_a_id">
                  {{ t('division.retirePair', { name: match.entry_a_name ?? '' }) }}
                </option>
                <option v-if="match.entry_b_id" :value="match.entry_b_id">
                  {{ t('division.retirePair', { name: match.entry_b_name ?? '' }) }}
                </option>
              </select>
              <button
                type="button"
                class="btn btn-danger"
                :disabled="busy"
                @click="recordRetirement(match)"
              >
                {{ t('division.recordRetirement') }}
              </button>
            </template>
            <button
              type="button"
              class="btn btn-outline"
              :disabled="busy"
              @click="activeFormMatchId = null"
            >
              {{ t('common.cancel') }}
            </button>
          </div>
        </div>
      </article>
    </section>

    <section
      v-if="division && ['locked', 'pool_play', 'knockout'].includes(division.status)"
      class="space-y-3"
    >
      <h2 class="text-2xl font-semibold">{{ t('division.pairs') }}</h2>
      <article
        v-for="entry in entries"
        :key="entry.id"
        class="card flex flex-wrap items-center justify-between gap-3 p-4"
      >
        <div>
          <p class="font-semibold">{{ entry.display_name }}</p>
          <p class="text-sm text-muted">
            {{ t(entryStatusKeys[entry.status] ?? 'division.status.unknown') }}
          </p>
        </div>
        <button
          v-if="entry.status === 'active'"
          type="button"
          class="btn btn-danger"
          :disabled="busy"
          @click="withdraw(entry)"
        >
          {{ t('division.withdraw') }}
        </button>
      </article>
    </section>

    <section v-if="pendingEdit" class="notice-warning space-y-3" role="alert">
      <p>{{ t('division.editWarning') }}</p>
      <ul class="list-inside list-disc">
        <li v-for="match in pendingEdit.affected" :key="match.id">
          {{ t(stageKeys[match.stage]) }} · {{ matchName(match) }}
        </li>
      </ul>
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          class="btn btn-danger"
          :disabled="busy"
          @click="confirmScoreEdit"
        >
          {{ t('division.confirmRecompute') }}
        </button>
        <button type="button" class="btn btn-outline" @click="pendingEdit = null">
          {{ t('common.cancel') }}
        </button>
      </div>
    </section>
  </main>
</template>
