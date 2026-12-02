<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import { listPlayers, listSkills, type Player, type SkillLevel } from '@/api/roster'
import {
  addEntry,
  createDivision,
  deleteDivision,
  deleteEntry,
  getFormatSuggestion,
  getTournament,
  listCourts,
  listDivisions,
  listEntries,
  replaceCourts,
  replaceEntryPlayer,
  updateDivision,
  updateEntry,
  updateTournament,
  type Court,
  type Division,
  type FormatSuggestion,
  type PairEntry,
  type Tournament,
} from '@/api/setup'
import { t } from '@/i18n'

const route = useRoute()
const tournamentId = computed(() => Number(route.params.id))
const tournament = ref<Tournament | null>(null)
const courts = ref<Court[]>([])
const divisions = ref<Division[]>([])
const entries = ref<Record<number, PairEntry[]>>({})
const suggestions = ref<Record<number, FormatSuggestion>>({})
const players = ref<Player[]>([])
const skills = ref<SkillLevel[]>([])
const error = ref('')
const busy = ref(false)
const rosterQuery = ref('')
const tournamentForm = reactive({
  name: '',
  start_date: '',
  end_date: '',
  rest_minutes: 10,
  match_minutes: 20,
  changeover_minutes: 3,
  closing_time: '',
})
const divisionForm = reactive({
  name: '',
  gender_group: 'men' as 'men' | 'women' | 'mixed',
  skill_level: '',
  format: 'round_robin' as 'round_robin' | 'pools_knockout',
  priority: 1,
  age_min: null as number | null,
  age_max: null as number | null,
  advance_per_pool: 2,
  third_place_match: false,
  points_to_win: 11,
  win_by: 2,
  best_of: 1 as 1 | 3,
  diff_cap: null as number | null,
  forfeit_score_winner: 11,
  forfeit_score_loser: 0,
})
const pairForms = reactive<Record<number, { first: number | ''; second: number | '' }>>({})
const replacementForms = reactive<Record<number, { player_id: number | ''; slot: 1 | 2 }>>({})

onMounted(load)

async function load(): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    const [current, courtList, divisionList, playerPage, skillLevels] = await Promise.all([
      getTournament(tournamentId.value),
      listCourts(tournamentId.value),
      listDivisions(tournamentId.value),
      listPlayers(rosterQuery.value),
      listSkills(),
    ])
    tournament.value = current
    Object.assign(tournamentForm, {
      name: current.name,
      start_date: current.start_date ?? '',
      end_date: current.end_date ?? '',
      rest_minutes: current.rest_minutes,
      match_minutes: current.match_minutes,
      changeover_minutes: current.changeover_minutes,
      closing_time: current.closing_time ?? '',
    })
    courts.value = courtList.map((court) => ({ ...court }))
    divisions.value = divisionList
    for (const division of divisionList) {
      pairForms[division.id] ??= { first: '', second: '' }
      replacementForms[division.id] ??= { player_id: '', slot: 1 }
    }
    players.value = playerPage.items
    skills.value = skillLevels
    if (!divisionForm.skill_level && skillLevels.length) {
      divisionForm.skill_level = skillLevels[0].key
    }

    const loadedEntries = await Promise.all(
      divisionList.map(async (division) => [division.id, await listEntries(division.id)] as const),
    )
    entries.value = Object.fromEntries(loadedEntries)
    for (const division of divisionList) {
      pairForms[division.id] ??= { first: '', second: '' }
      replacementForms[division.id] ??= { player_id: '', slot: 1 }
      suggestions.value[division.id] = await getFormatSuggestion(division.id)
    }
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

async function searchRoster(): Promise<void> {
  try {
    players.value = (await listPlayers(rosterQuery.value)).items
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function saveTournament(): Promise<void> {
  if (!tournament.value) return
  try {
    tournament.value = await updateTournament(tournamentId.value, {
      name: tournamentForm.name,
      start_date: tournamentForm.start_date || null,
      end_date: tournamentForm.end_date || null,
      rest_minutes: tournamentForm.rest_minutes,
      match_minutes: tournamentForm.match_minutes,
      changeover_minutes: tournamentForm.changeover_minutes,
      closing_time: tournamentForm.closing_time || null,
    })
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

function addCourt(): void {
  courts.value.push({ name: `${t('tournament.courts')} ${courts.value.length + 1}`, is_available: true })
}

function removeCourt(index: number): void {
  if (courts.value.length > 1) courts.value.splice(index, 1)
}

async function saveCourts(): Promise<void> {
  try {
    courts.value = await replaceCourts(tournamentId.value, courts.value)
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function addDivision(): Promise<void> {
  try {
    await createDivision(tournamentId.value, { ...divisionForm })
    divisionForm.name = ''
    divisionForm.priority += 1
    divisionForm.age_min = null
    divisionForm.age_max = null
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function saveDivision(division: Division): Promise<void> {
  try {
    const updated = await updateDivision(division.id, {
      name: division.name,
      gender_group: division.gender_group,
      skill_level: division.skill_level,
      age_min: division.age_min,
      age_max: division.age_max,
      format: division.format,
      priority: division.priority,
      advance_per_pool: division.advance_per_pool,
      third_place_match: division.third_place_match,
      points_to_win: division.points_to_win,
      win_by: division.win_by,
      best_of: division.best_of,
      diff_cap: division.diff_cap,
      forfeit_score_winner: division.forfeit_score_winner,
      forfeit_score_loser: division.forfeit_score_loser,
    })
    Object.assign(division, updated)
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function removeDivision(division: Division): Promise<void> {
  if (!window.confirm(t('common.confirmDelete'))) return
  try {
    await deleteDivision(division.id)
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function addPair(divisionId: number): Promise<void> {
  const form = pairForms[divisionId]
  if (!form || form.first === '' || form.second === '') return
  try {
    await addEntry(divisionId, [Number(form.first), Number(form.second)])
    pairForms[divisionId] = { first: '', second: '' }
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function setPaid(entry: PairEntry, paid: boolean): Promise<void> {
  try {
    await updateEntry(entry.id, { paid })
    entry.paid = paid
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function replacePlayer(divisionId: number, entry: PairEntry): Promise<void> {
  const form = replacementForms[divisionId]
  if (!form || form.player_id === '') return
  try {
    await replaceEntryPlayer(entry.id, Number(form.player_id), form.slot)
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function removeEntry(entry: PairEntry): Promise<void> {
  if (!window.confirm(t('common.confirmDelete'))) return
  try {
    await deleteEntry(entry.id)
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

function messageOf(reason: unknown): string {
  return reason instanceof ApiError ? reason.message : String(reason)
}
</script>

<template>
  <div class="grid gap-8">
    <section>
      <RouterLink class="underline" to="/tournaments">{{ t('nav.tournaments') }}</RouterLink>
      <h1 class="mt-3 text-3xl font-semibold">{{ t('tournament.details') }}</h1>
      <RouterLink
        v-if="tournament"
        class="btn btn-outline mt-3 inline-block"
        :to="`/tournaments/${tournament.id}/courts`"
      >
        {{ t('tournament.courtBoard') }}
      </RouterLink>
      <RouterLink
        v-if="tournament"
        class="btn btn-outline ml-2 mt-3 inline-block"
        :to="`/tournaments/${tournament.id}/audit`"
      >
        {{ t('tournament.audit') }}
      </RouterLink>
      <p v-if="error" role="alert" class="notice-error mt-3">{{ error }}</p>
      <p v-if="busy" class="text-muted mt-3">{{ t('common.loading') }}</p>
    </section>

    <section v-if="tournament" class="card p-6">
      <form class="grid gap-4 sm:grid-cols-3" @submit.prevent="saveTournament">
        <label class="grid gap-1">
          <span>{{ t('tournaments.name') }}</span>
          <input v-model="tournamentForm.name" required class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.dateStart') }}</span>
          <input v-model="tournamentForm.start_date" type="date" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.dateEnd') }}</span>
          <input v-model="tournamentForm.end_date" type="date" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.restMinutes') }}</span>
          <input v-model.number="tournamentForm.rest_minutes" type="number" min="0" max="240" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.matchMinutes') }}</span>
          <input v-model.number="tournamentForm.match_minutes" type="number" min="1" max="240" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.changeoverMinutes') }}</span>
          <input v-model.number="tournamentForm.changeover_minutes" type="number" min="0" max="60" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.closingTime') }}</span>
          <input v-model="tournamentForm.closing_time" type="time" class="rounded border p-2" />
        </label>
        <button class="btn btn-primary w-fit sm:col-span-3">
          {{ t('tournament.saveDetails') }}
        </button>
      </form>
    </section>

    <section class="card p-6">
      <h2 class="text-xl font-semibold">{{ t('tournament.courts') }}</h2>
      <div class="mt-4 grid gap-3">
        <div v-for="(court, index) in courts" :key="court.id ?? index" class="flex gap-2">
          <input v-model="court.name" maxlength="64" class="min-w-0 flex-1 rounded border p-2" />
          <button class="btn btn-outline" :aria-label="t('common.delete')" @click="removeCourt(index)">
            {{ t('common.delete') }}
          </button>
        </div>
      </div>
      <div class="mt-4 flex gap-2">
        <button class="btn btn-outline" @click="addCourt">{{ t('tournament.addCourt') }}</button>
        <button class="btn btn-primary" @click="saveCourts">
          {{ t('tournament.saveCourts') }}
        </button>
      </div>
    </section>

    <section class="card p-6">
      <h2 class="text-xl font-semibold">{{ t('tournament.addDivision') }}</h2>
      <form class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4" @submit.prevent="addDivision">
        <input v-model="divisionForm.name" required maxlength="120" class="rounded border p-2" :placeholder="t('tournament.divisionName')" />
        <select v-model="divisionForm.gender_group" class="rounded border p-2">
          <option value="men">{{ t('tournament.men') }}</option>
          <option value="women">{{ t('tournament.women') }}</option>
          <option value="mixed">{{ t('tournament.mixed') }}</option>
        </select>
        <select v-model="divisionForm.skill_level" required class="rounded border p-2">
          <option v-for="skill in skills" :key="skill.key" :value="skill.key">{{ skill.label }}</option>
        </select>
        <select v-model="divisionForm.format" class="rounded border p-2">
          <option value="round_robin">{{ t('tournament.roundRobin') }}</option>
          <option value="pools_knockout">{{ t('tournament.poolsKnockout') }}</option>
        </select>
        <label class="grid gap-1">
          <span>{{ t('tournament.priority') }}</span>
          <input v-model.number="divisionForm.priority" type="number" min="1" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.ageMin') }}</span>
          <input v-model.number="divisionForm.age_min" type="number" min="1" max="120" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.ageMax') }}</span>
          <input v-model.number="divisionForm.age_max" type="number" min="1" max="120" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.advancePerPool') }}</span>
          <input v-model.number="divisionForm.advance_per_pool" type="number" min="1" max="16" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.pointsToWin') }}</span>
          <input v-model.number="divisionForm.points_to_win" type="number" min="1" max="99" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.winBy') }}</span>
          <input v-model.number="divisionForm.win_by" type="number" min="0" max="20" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.bestOf') }}</span>
          <select v-model="divisionForm.best_of" class="rounded border p-2">
            <option :value="1">1</option>
            <option :value="3">3</option>
          </select>
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.diffCap') }}</span>
          <input v-model.number="divisionForm.diff_cap" type="number" min="1" max="99" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.forfeitWinner') }}</span>
          <input v-model.number="divisionForm.forfeit_score_winner" type="number" min="1" max="99" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('tournament.forfeitLoser') }}</span>
          <input v-model.number="divisionForm.forfeit_score_loser" type="number" min="0" max="99" class="rounded border p-2" />
        </label>
        <label class="flex items-center gap-2">
          <input v-model="divisionForm.third_place_match" type="checkbox" />
          {{ t('tournament.thirdPlace') }}
        </label>
        <button class="btn btn-primary">{{ t('tournament.addDivision') }}</button>
      </form>
    </section>

    <section>
      <h2 class="mb-4 text-2xl font-semibold">{{ t('tournament.divisions') }}</h2>
      <p v-if="!divisions.length" class="card card-empty text-muted">
        {{ t('roster.empty') }}
      </p>
      <div class="grid gap-5">
        <article
          v-for="division in divisions"
          :key="division.id"
          class="card p-6"
        >
          <div class="mb-4 flex flex-wrap gap-4">
            <RouterLink class="underline" :to="`/divisions/${division.id}`">
              {{ t('division.title') }}
            </RouterLink>
            <RouterLink
              v-if="division.format === 'pools_knockout'"
              class="underline"
              :to="`/divisions/${division.id}/draw`"
            >
              {{ t('draw.title') }}
            </RouterLink>
          </div>
          <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label class="grid gap-1">
              <span>{{ t('tournament.divisionName') }}</span>
              <input v-model="division.name" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.genderGroup') }}</span>
              <select v-model="division.gender_group" class="rounded border p-2">
                <option value="men">{{ t('tournament.men') }}</option>
                <option value="women">{{ t('tournament.women') }}</option>
                <option value="mixed">{{ t('tournament.mixed') }}</option>
              </select>
            </label>
            <label class="grid gap-1">
              <span>{{ t('roster.skill') }}</span>
              <select v-model="division.skill_level" class="rounded border p-2">
                <option v-for="skill in skills" :key="skill.key" :value="skill.key">{{ skill.label }}</option>
              </select>
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.format') }}</span>
              <select v-model="division.format" class="rounded border p-2">
                <option value="round_robin">{{ t('tournament.roundRobin') }}</option>
                <option value="pools_knockout">{{ t('tournament.poolsKnockout') }}</option>
              </select>
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.priority') }}</span>
              <input v-model.number="division.priority" type="number" min="1" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.ageMin') }}</span>
              <input v-model.number="division.age_min" type="number" min="1" max="120" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.ageMax') }}</span>
              <input v-model.number="division.age_max" type="number" min="1" max="120" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.advancePerPool') }}</span>
              <input v-model.number="division.advance_per_pool" type="number" min="1" max="16" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.pointsToWin') }}</span>
              <input v-model.number="division.points_to_win" type="number" min="1" max="99" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.winBy') }}</span>
              <input v-model.number="division.win_by" type="number" min="0" max="20" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.bestOf') }}</span>
              <select v-model="division.best_of" class="rounded border p-2">
                <option :value="1">1</option>
                <option :value="3">3</option>
              </select>
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.diffCap') }}</span>
              <input v-model.number="division.diff_cap" type="number" min="1" max="99" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.forfeitWinner') }}</span>
              <input v-model.number="division.forfeit_score_winner" type="number" min="1" max="99" class="rounded border p-2" />
            </label>
            <label class="grid gap-1">
              <span>{{ t('tournament.forfeitLoser') }}</span>
              <input v-model.number="division.forfeit_score_loser" type="number" min="0" max="99" class="rounded border p-2" />
            </label>
            <label class="flex items-center gap-2">
              <input v-model="division.third_place_match" type="checkbox" />
              {{ t('tournament.thirdPlace') }}
            </label>
            <div class="flex items-end gap-2 lg:col-span-4">
              <button class="btn btn-primary" @click="saveDivision(division)">
                {{ t('tournament.saveDivision') }}
              </button>
              <button class="rounded border px-4 py-2" @click="removeDivision(division)">
                {{ t('tournament.deleteDivision') }}
              </button>
            </div>
          </div>
          <p v-if="suggestions[division.id]" class="text-muted mt-4 text-sm">
            {{ t('tournament.suggestedFormat') }}: {{ suggestions[division.id].message }}
          </p>

          <div class="mt-5 border-t pt-5">
            <h3 class="font-semibold">{{ t('tournament.entries') }} ({{ entries[division.id]?.length ?? 0 }})</h3>
            <form class="mt-3 flex flex-wrap gap-2" @submit.prevent="searchRoster">
              <input v-model="rosterQuery" class="min-w-48 rounded border p-2" :placeholder="t('tournament.searchPlayers')" />
              <button class="rounded border px-4 py-2">{{ t('tournament.searchPlayers') }}</button>
            </form>
            <form class="mt-3 flex flex-wrap gap-2" @submit.prevent="addPair(division.id)">
              <select v-model="pairForms[division.id].first" required class="min-w-48 rounded border p-2">
                <option value="" disabled>{{ t('tournament.playerOne') }}</option>
                <option v-for="player in players" :key="player.id" :value="player.id">
                  {{ player.first_name }} {{ player.last_name }}
                </option>
              </select>
              <select v-model="pairForms[division.id].second" required class="min-w-48 rounded border p-2">
                <option value="" disabled>{{ t('tournament.playerTwo') }}</option>
                <option v-for="player in players" :key="player.id" :value="player.id">
                  {{ player.first_name }} {{ player.last_name }}
                </option>
              </select>
              <button class="btn btn-primary">{{ t('tournament.addPair') }}</button>
            </form>
            <div class="mt-4 grid gap-3">
              <div
                v-for="entry in entries[division.id] ?? []"
                :key="entry.id"
                class="surface-muted grid gap-3 rounded-lg p-4 lg:grid-cols-[1fr_auto_2fr_auto]"
              >
                <strong class="self-center">{{ entry.display_name }}</strong>
                <label class="flex items-center gap-2">
                  <input :checked="entry.paid" type="checkbox" @change="setPaid(entry, ($event.target as HTMLInputElement).checked)" />
                  {{ t('tournament.paid') }}
                </label>
                <div class="flex flex-wrap gap-2">
                  <select v-model="replacementForms[division.id].slot" class="rounded border p-2">
                    <option :value="1">1</option>
                    <option :value="2">2</option>
                  </select>
                  <select v-model="replacementForms[division.id].player_id" class="min-w-40 rounded border p-2">
                    <option value="">{{ t('tournament.replacePlayer') }}</option>
                    <option v-for="player in players" :key="player.id" :value="player.id">
                      {{ player.first_name }} {{ player.last_name }}
                    </option>
                  </select>
                  <button class="rounded border px-3 py-2" @click="replacePlayer(division.id, entry)">
                    {{ t('tournament.replacePlayer') }}
                  </button>
                </div>
                <button class="btn btn-danger" @click="removeEntry(entry)">
                  {{ t('tournament.removePair') }}
                </button>
              </div>
            </div>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>
