<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ApiError } from '@/api/client'
import {
  anonymizePlayer,
  commitPlayerImport,
  createPlayer,
  downloadPlayerTemplate,
  listPlayers,
  listSkills,
  previewPlayerCsv,
  replaceSkills,
  updatePlayer,
  type ImportPreview,
  type Player,
  type PlayerFields,
  type SkillLevel,
} from '@/api/roster'
import { t } from '@/i18n'

const players = ref<Player[]>([])
const skills = ref<SkillLevel[]>([])
const skillDraft = ref<Array<{ key: string; label: string }>>([])
const query = ref('')
const editingId = ref<number | null>(null)
const busy = ref(false)
const error = ref('')
const importError = ref('')
const preview = ref<ImportPreview | null>(null)
const form = reactive<PlayerFields>(emptyPlayer())

const validImportRows = computed(() => {
  if (!preview.value || preview.value.file_errors.length) return []
  return preview.value.rows.filter(
    (row) =>
      row.errors.length === 0 &&
      row.first_name &&
      row.last_name &&
      row.gender &&
      row.skill_level,
  )
})

onMounted(async () => {
  await load()
})

function emptyPlayer(): PlayerFields {
  return {
    first_name: '',
    last_name: '',
    nickname: null,
    gender: 'male',
    skill_level: '',
    phone: null,
    birth_year: null,
    notes: null,
  }
}

async function load(): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    const [page, levels] = await Promise.all([listPlayers(query.value), listSkills()])
    players.value = page.items
    skills.value = levels
    skillDraft.value = levels.map(({ key, label }) => ({ key, label }))
    if (!form.skill_level && levels.length) form.skill_level = levels[0].key
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

function addSkillLevel(): void {
  skillDraft.value.push({ key: '', label: '' })
}

function removeSkillLevel(index: number): void {
  if (skillDraft.value.length > 1) skillDraft.value.splice(index, 1)
}

async function saveSkillLevels(): Promise<void> {
  try {
    skills.value = await replaceSkills(skillDraft.value)
    skillDraft.value = skills.value.map(({ key, label }) => ({ key, label }))
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function savePlayer(): Promise<void> {
  error.value = ''
  try {
    if (editingId.value === null) {
      await createPlayer({ ...form })
    } else {
      await updatePlayer(editingId.value, { ...form })
    }
    resetForm()
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

function startEdit(player: Player): void {
  editingId.value = player.id
  Object.assign(form, {
    first_name: player.first_name,
    last_name: player.last_name,
    nickname: player.nickname,
    gender: player.gender,
    skill_level: player.skill_level,
    phone: player.phone,
    birth_year: player.birth_year,
    notes: player.notes,
  })
}

function resetForm(): void {
  editingId.value = null
  Object.assign(form, emptyPlayer())
  if (skills.value.length) form.skill_level = skills.value[0].key
}

async function removePlayer(player: Player): Promise<void> {
  if (!window.confirm(t('common.confirmDelete'))) return
  try {
    await anonymizePlayer(player.id)
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function selectCsv(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  preview.value = null
  importError.value = ''
  if (!file) return
  try {
    preview.value = await previewPlayerCsv(await file.text())
  } catch (reason) {
    importError.value = t('common.error') + messageOf(reason)
  }
  input.value = ''
}

async function importValidRows(): Promise<void> {
  const rows: PlayerFields[] = validImportRows.value.map((row) => ({
    first_name: row.first_name ?? '',
    last_name: row.last_name ?? '',
    nickname: row.nickname,
    gender: row.gender ?? 'male',
    skill_level: row.skill_level ?? '',
    phone: row.phone,
    birth_year: row.birth_year,
    notes: row.notes,
  }))
  try {
    const result = await commitPlayerImport(rows)
    importError.value = `${t('roster.imported')} ${result.created}`
    preview.value = null
    await load()
  } catch (reason) {
    importError.value = t('common.error') + messageOf(reason)
  }
}

async function downloadTemplate(): Promise<void> {
  try {
    await downloadPlayerTemplate()
  } catch (reason) {
    importError.value = t('common.error') + messageOf(reason)
  }
}

function messageOf(reason: unknown): string {
  return reason instanceof ApiError ? reason.message : String(reason)
}
</script>

<template>
  <div class="grid gap-8">
    <section>
      <h1 class="text-3xl font-semibold">{{ t('roster.heading') }}</h1>
      <form class="mt-4 flex gap-2" @submit.prevent="load">
        <input v-model="query" class="min-w-0 flex-1 rounded border p-2" :placeholder="t('roster.search')" />
        <button class="rounded border px-4 py-2">{{ t('roster.search') }}</button>
      </form>
      <p v-if="error" role="alert" class="mt-3 text-red-700">{{ error }}</p>
    </section>

    <section class="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 class="text-xl font-semibold">
        {{ editingId === null ? t('roster.add') : t('roster.edit') }}
      </h2>
      <form class="mt-4 grid gap-4 sm:grid-cols-2" @submit.prevent="savePlayer">
        <label class="grid gap-1">
          <span>{{ t('roster.firstName') }}</span>
          <input v-model="form.first_name" required maxlength="100" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.lastName') }}</span>
          <input v-model="form.last_name" required maxlength="100" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.nickname') }}</span>
          <input v-model="form.nickname" maxlength="100" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.gender') }}</span>
          <select v-model="form.gender" class="rounded border p-2">
            <option value="male">{{ t('roster.male') }}</option>
            <option value="female">{{ t('roster.female') }}</option>
          </select>
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.skill') }}</span>
          <select v-model="form.skill_level" required class="rounded border p-2">
            <option v-for="level in skills" :key="level.key" :value="level.key">
              {{ level.label }}
            </option>
          </select>
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.phone') }}</span>
          <input v-model="form.phone" maxlength="64" class="rounded border p-2" />
        </label>
        <label class="grid gap-1">
          <span>{{ t('roster.birthYear') }}</span>
          <input v-model.number="form.birth_year" type="number" min="1900" max="2100" class="rounded border p-2" />
        </label>
        <label class="grid gap-1 sm:col-span-2">
          <span>{{ t('roster.notes') }}</span>
          <textarea v-model="form.notes" maxlength="2000" rows="2" class="rounded border p-2" />
        </label>
        <div class="flex gap-2 sm:col-span-2">
          <button class="rounded bg-blue-700 px-4 py-2 text-white">{{ t('common.save') }}</button>
          <button v-if="editingId !== null" type="button" class="rounded border px-4 py-2" @click="resetForm">
            {{ t('common.cancel') }}
          </button>
        </div>
      </form>
    </section>

    <section class="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 class="text-xl font-semibold">{{ t('roster.import') }}</h2>
      <div class="mt-4 flex flex-wrap items-center gap-3">
        <button type="button" class="rounded border px-4 py-2" @click="downloadTemplate">
          {{ t('roster.template') }}
        </button>
        <label class="rounded border px-4 py-2">
          {{ t('roster.preview') }}
          <input class="sr-only" type="file" accept=".csv,text/csv" @change="selectCsv" />
        </label>
      </div>
      <p v-if="importError" role="alert" class="mt-3">{{ importError }}</p>
      <ul v-if="preview?.file_errors.length" class="mt-3 list-disc pl-6 text-red-700">
        <li v-for="message in preview.file_errors" :key="message">{{ message }}</li>
      </ul>
      <div v-if="preview && !preview.file_errors.length" class="mt-4 overflow-x-auto">
        <table class="w-full border-collapse text-left text-sm">
          <thead>
            <tr class="border-b">
              <th class="p-2">{{ t('roster.row') }}</th>
              <th class="p-2">{{ t('roster.firstName') }}</th>
              <th class="p-2">{{ t('roster.lastName') }}</th>
              <th class="p-2">{{ t('roster.skill') }}</th>
              <th class="p-2">{{ t('roster.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in preview.rows" :key="row.row_number" class="border-b align-top">
              <td class="p-2">{{ row.row_number }}</td>
              <td class="p-2">{{ row.first_name }}</td>
              <td class="p-2">{{ row.last_name }}</td>
              <td class="p-2">{{ row.skill_level }}</td>
              <td class="p-2 text-red-700">
                <span v-if="row.duplicate_player_id">{{ t('roster.duplicate') }} </span>
                {{ row.errors.join('; ') }}
              </td>
            </tr>
          </tbody>
        </table>
        <button
          class="mt-4 rounded bg-blue-700 px-4 py-2 text-white disabled:opacity-50"
          :disabled="!validImportRows.length"
          @click="importValidRows"
        >
          {{ t('roster.commitImport') }} ({{ validImportRows.length }})
        </button>
      </div>
    </section>

    <section class="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 class="text-xl font-semibold">{{ t('roster.skillLevels') }}</h2>
      <div class="mt-4 grid gap-3">
        <div v-for="(level, index) in skillDraft" :key="index" class="grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
          <label class="grid gap-1">
            <span>{{ t('roster.skillKey') }}</span>
            <input v-model="level.key" required pattern="[a-z][a-z0-9_]*" class="rounded border p-2" />
          </label>
          <label class="grid gap-1">
            <span>{{ t('roster.skillLabel') }}</span>
            <input v-model="level.label" required class="rounded border p-2" />
          </label>
          <button type="button" class="self-end rounded border px-3 py-2" @click="removeSkillLevel(index)">
            {{ t('common.delete') }}
          </button>
        </div>
      </div>
      <div class="mt-4 flex gap-2">
        <button type="button" class="rounded border px-4 py-2" @click="addSkillLevel">
          {{ t('roster.addSkillLevel') }}
        </button>
        <button type="button" class="rounded bg-blue-700 px-4 py-2 text-white" @click="saveSkillLevels">
          {{ t('roster.saveSkillLevels') }}
        </button>
      </div>
    </section>

    <section class="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 class="text-xl font-semibold">{{ t('roster.heading') }} ({{ players.length }})</h2>
      <p v-if="busy" class="mt-3">{{ t('common.loading') }}</p>
      <p v-else-if="!players.length" class="mt-3 text-slate-600">{{ t('roster.empty') }}</p>
      <div v-else class="mt-4 overflow-x-auto">
        <table class="w-full border-collapse text-left">
          <thead>
            <tr class="border-b">
              <th class="p-2">{{ t('roster.firstName') }}</th>
              <th class="p-2">{{ t('roster.lastName') }}</th>
              <th class="p-2">{{ t('roster.skill') }}</th>
              <th class="p-2">{{ t('roster.actions') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="player in players" :key="player.id" class="border-b">
              <td class="p-2">{{ player.first_name }}</td>
              <td class="p-2">{{ player.last_name }}</td>
              <td class="p-2">{{ skills.find((level) => level.key === player.skill_level)?.label }}</td>
              <td class="p-2">
                <div class="flex gap-3">
                  <button class="text-blue-700 underline" @click="startEdit(player)">{{ t('common.edit') }}</button>
                  <button class="text-red-700 underline" @click="removePlayer(player)">{{ t('roster.anonymize') }}</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>
