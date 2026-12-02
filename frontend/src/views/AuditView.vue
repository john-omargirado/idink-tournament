<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ApiError } from '@/api/client'
import { listAudit, type AuditLogEntry } from '@/api/audit'
import { t } from '@/i18n'

const route = useRoute()
const tournamentId = computed(() => Number(route.params.id))
const entries = ref<AuditLogEntry[]>([])
const entityType = ref('')
const entityId = ref('')
const page = ref(1)
const busy = ref(false)
const error = ref('')

onMounted(() => void load())

async function load(): Promise<void> {
  busy.value = true
  error.value = ''
  try {
    entries.value = await listAudit(tournamentId.value, {
      entityType: entityType.value || undefined,
      entityId: entityId.value ? Number(entityId.value) : undefined,
      page: page.value,
    })
  } catch (reason) {
    error.value =
      reason instanceof ApiError
        ? reason.message
        : String(reason)
  } finally {
    busy.value = false
  }
}

async function applyFilters(): Promise<void> {
  page.value = 1
  await load()
}

async function changePage(delta: number): Promise<void> {
  page.value += delta
  await load()
}
</script>

<template>
  <main class="mx-auto max-w-6xl space-y-6 p-4">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <RouterLink class="underline" :to="`/tournaments/${tournamentId}`">
          {{ t('audit.backToTournament') }}
        </RouterLink>
        <h1 class="mt-3 text-3xl font-semibold">{{ t('audit.title') }}</h1>
      </div>
      <button type="button" class="btn btn-outline" :disabled="busy" @click="load">
        {{ t('division.refresh') }}
      </button>
    </header>

    <form class="card flex flex-wrap items-end gap-3 p-4" @submit.prevent="applyFilters">
      <label class="grid gap-1">
        <span>{{ t('audit.entityType') }}</span>
        <input v-model="entityType" class="rounded border p-2" />
      </label>
      <label class="grid gap-1">
        <span>{{ t('audit.entityId') }}</span>
        <input v-model="entityId" type="number" min="1" class="rounded border p-2" />
      </label>
      <button class="btn btn-primary" :disabled="busy">{{ t('audit.filter') }}</button>
    </form>

    <p v-if="error" role="alert" class="notice-error">{{ t('common.error') }}{{ error }}</p>
    <p v-if="busy" class="text-muted">{{ t('common.loading') }}</p>
    <p v-if="!busy && !entries.length" class="card card-empty text-muted">
      {{ t('audit.empty') }}
    </p>
    <section v-for="entry in entries" :key="entry.id" class="card space-y-2 p-4">
      <div class="flex flex-wrap justify-between gap-2">
        <strong>{{ entry.action }}</strong>
        <time :datetime="entry.occurred_at">
          {{ new Date(entry.occurred_at).toLocaleString() }}
        </time>
      </div>
      <p v-if="entry.entity_type || entry.entity_id" class="text-sm text-muted">
        {{ entry.entity_type ?? '' }} {{ entry.entity_id ?? '' }}
      </p>
      <p v-if="entry.note">{{ entry.note }}</p>
      <details v-if="entry.before_json || entry.after_json">
        <summary>{{ t('audit.changes') }}</summary>
        <div class="mt-2 grid gap-2 md:grid-cols-2">
          <div v-if="entry.before_json">
            <p class="mb-1 text-sm font-semibold">{{ t('audit.before') }}</p>
            <pre class="overflow-x-auto rounded bg-slate-950/5 p-3">{{ entry.before_json }}</pre>
          </div>
          <div v-if="entry.after_json">
            <p class="mb-1 text-sm font-semibold">{{ t('audit.after') }}</p>
            <pre class="overflow-x-auto rounded bg-slate-950/5 p-3">{{ entry.after_json }}</pre>
          </div>
        </div>
      </details>
    </section>

    <nav class="flex items-center justify-between" :aria-label="t('audit.pagesLabel')">
      <button
        type="button"
        class="btn btn-outline"
        :disabled="busy || page <= 1"
        @click="changePage(-1)"
      >
        {{ t('audit.previous') }}
      </button>
      <span>{{ t('audit.page', { page }) }}</span>
      <button
        type="button"
        class="btn btn-outline"
        :disabled="busy || entries.length < 50"
        @click="changePage(1)"
      >
        {{ t('audit.next') }}
      </button>
    </nav>
  </main>
</template>
