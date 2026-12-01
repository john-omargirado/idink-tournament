<script setup lang="ts">
import { t } from '@/i18n'
</script>

<template>
  <section class="rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
    <h1 class="text-3xl font-semibold">{{ t('home.heading') }}</h1>
    <p class="mt-3 text-slate-600">{{ t('home.placeholder') }}</p>
  </section>
</template>
