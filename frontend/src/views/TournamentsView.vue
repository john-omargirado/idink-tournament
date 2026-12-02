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
      <p v-if="error" role="alert" class="notice-error mt-3">{{ error }}</p>
    </section>

    <form class="card flex flex-wrap gap-3 p-6" @submit.prevent="addTournament">
      <label class="min-w-60 flex-1">
        <span class="sr-only">{{ t('tournaments.name') }}</span>
        <input v-model="name" required maxlength="120" class="w-full rounded border p-2" :placeholder="t('tournaments.name')" />
      </label>
      <button class="btn btn-primary">{{ t('tournaments.create') }}</button>
    </form>

    <p v-if="busy" class="text-muted">{{ t('common.loading') }}</p>
    <p v-else-if="!tournaments.length" class="text-muted">{{ t('tournaments.empty') }}</p>
    <div v-else class="grid gap-4">
      <article
        v-for="tournament in tournaments"
        :key="tournament.id"
        class="card flex flex-wrap items-center justify-between gap-4 p-6"
      >
        <div>
          <h2 class="text-xl font-semibold">{{ tournament.name }}</h2>
          <p class="text-muted mt-1 text-sm">
            {{ t('tournament.status') }}: {{ tournament.status }}
            <span v-if="tournament.is_active"> · {{ t('tournaments.active') }}</span>
          </p>
          <p v-if="tournament.start_date" class="text-muted mt-1 text-sm">
            {{ tournament.start_date }}<span v-if="tournament.end_date"> – {{ tournament.end_date }}</span>
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <RouterLink class="btn btn-outline" :to="`/tournaments/${tournament.id}`">
            {{ t('tournaments.open') }}
          </RouterLink>
          <button
            v-if="!tournament.is_active"
            class="btn btn-outline"
            @click="activate(tournament.id)"
          >
            {{ t('tournaments.activate') }}
          </button>
          <button class="btn btn-outline" @click="duplicate(tournament.id)">
            {{ t('tournaments.duplicate') }}
          </button>
        </div>
      </article>
    </div>
  </div>
</template>
