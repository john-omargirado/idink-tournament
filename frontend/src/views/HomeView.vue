<script setup lang="ts">
import { t } from '@/i18n'
</script>

<template>
  <section class="card p-8">
    <h1 class="text-3xl font-semibold">{{ t('home.heading') }}</h1>
    <p class="text-muted mt-3">{{ t('home.placeholder') }}</p>
    <div class="mt-6 flex flex-wrap gap-3">
      <RouterLink class="btn btn-primary" to="/roster">
        {{ t('home.roster') }}
      </RouterLink>
      <RouterLink class="btn btn-outline" to="/tournaments">
        {{ t('home.tournaments') }}
      </RouterLink>
    </div>
  </section>
</template>
