<script setup lang="ts">
import { t } from '@/i18n'

document.title = t('app.title')
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <header class="border-b border-slate-200 bg-white">
      <nav class="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
        <RouterLink class="text-lg font-semibold" to="/">{{ t('app.title') }}</RouterLink>
        <div class="flex gap-5">
          <RouterLink to="/">{{ t('nav.home') }}</RouterLink>
          <RouterLink to="/about">{{ t('nav.about') }}</RouterLink>
        </div>
      </nav>
    </header>
    <main class="mx-auto max-w-5xl px-6 py-10">
      <RouterView />
    </main>
  </div>
</template>
