<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ApiError } from '@/api/client'
import {
  activateTournament,
  createTournament,
  duplicateTournament,
  listTournaments,
  type Tournament,
} from '@/api/setup'
import { t } from '@/i18n'

const tournaments = ref<Tournament[]>([])
const name = ref('')
const error = ref('')
const busy = ref(false)

onMounted(load)

async function load(): Promise<void> {
  busy.value = true
  try {
    tournaments.value = await listTournaments()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  } finally {
    busy.value = false
  }
}

async function addTournament(): Promise<void> {
  error.value = ''
  try {
    await createTournament({ name: name.value.trim() })
    name.value = ''
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function activate(id: number): Promise<void> {
  try {
    await activateTournament(id)
    await load()
  } catch (reason) {
    error.value = t('common.error') + messageOf(reason)
  }
}

async function duplicate(id: number): Promise<void> {
  try {
    await duplicateTournament(id)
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
      <h1 class="text-3xl font-semibold">{{ t('tournaments.heading') }}</h1>
      <p v-if="error" role="alert" class="mt-3 text-red-700">{{ error }}</p>
    </section>

    <form class="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-6 shadow-sm" @submit.prevent="addTournament">
      <label class="min-w-60 flex-1">
        <span class="sr-only">{{ t('tournaments.name') }}</span>
        <input v-model="name" required maxlength="120" class="w-full rounded border p-2" :placeholder="t('tournaments.name')" />
      </label>
      <button class="rounded bg-blue-700 px-4 py-2 text-white">{{ t('tournaments.create') }}</button>
    </form>

    <p v-if="busy" class="text-slate-600">{{ t('common.loading') }}</p>
    <p v-else-if="!tournaments.length" class="text-slate-600">{{ t('tournaments.empty') }}</p>
    <div v-else class="grid gap-4">
      <article
        v-for="tournament in tournaments"
        :key="tournament.id"
        class="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div>
          <h2 class="text-xl font-semibold">{{ tournament.name }}</h2>
          <p class="mt-1 text-sm text-slate-600">
            {{ t('tournament.status') }}: {{ tournament.status }}
            <span v-if="tournament.is_active"> · {{ t('tournaments.active') }}</span>
          </p>
          <p v-if="tournament.start_date" class="mt-1 text-sm text-slate-600">
            {{ tournament.start_date }}<span v-if="tournament.end_date"> – {{ tournament.end_date }}</span>
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <RouterLink class="rounded border px-3 py-2" :to="`/tournaments/${tournament.id}`">
            {{ t('tournaments.open') }}
          </RouterLink>
          <button
            v-if="!tournament.is_active"
            class="rounded border px-3 py-2"
            @click="activate(tournament.id)"
          >
            {{ t('tournaments.activate') }}
          </button>
          <button class="rounded border px-3 py-2" @click="duplicate(tournament.id)">
            {{ t('tournaments.duplicate') }}
          </button>
        </div>
      </article>
    </div>
  </div>
</template>
