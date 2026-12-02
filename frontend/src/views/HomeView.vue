<script setup lang="ts">
import { t } from '@/i18n'
</script>

<template>
  <section class="rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
    <h1 class="text-3xl font-semibold">{{ t('home.heading') }}</h1>
    <p class="mt-3 text-slate-600">{{ t('home.placeholder') }}</p>
    <div class="mt-6 flex flex-wrap gap-3">
      <RouterLink class="rounded-lg bg-blue-700 px-4 py-2 text-white" to="/roster">
        {{ t('home.roster') }}
      </RouterLink>
      <RouterLink class="rounded-lg border border-slate-300 px-4 py-2" to="/tournaments">
        {{ t('home.tournaments') }}
      </RouterLink>
    </div>
  </section>
</template>
