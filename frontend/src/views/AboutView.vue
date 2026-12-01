<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { getAbout, type AboutResponse } from '@/api/system'
import { t } from '@/i18n'

const about = ref<AboutResponse | null>(null)
const failed = ref(false)

onMounted(async () => {
  try {
    about.value = await getAbout()
  } catch {
    failed.value = true
  }
})
</script>

<template>
  <section class="rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
    <h1 class="text-3xl font-semibold">{{ t('about.heading') }}</h1>
    <p v-if="!about && !failed" class="mt-5">{{ t('about.loading') }}</p>
    <p v-else-if="failed" class="mt-5 text-red-700">{{ t('about.error') }}</p>
    <template v-else-if="about">
      <dl class="mt-5 grid gap-2 sm:grid-cols-2">
        <dt class="font-medium">{{ t('about.version') }}</dt>
        <dd>{{ about.version }}</dd>
        <dt class="font-medium">{{ t('about.schemaVersion') }}</dt>
        <dd>{{ about.schema_version }}</dd>
      </dl>
      <h2 class="mt-8 text-xl font-semibold">{{ t('about.changelog') }}</h2>
      <pre class="mt-3 whitespace-pre-wrap rounded-lg bg-slate-100 p-4 text-sm">{{ about.changelog }}</pre>
    </template>
  </section>
</template>
