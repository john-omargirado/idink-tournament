<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { clearSessionToken, getSessionToken } from '@/api/client'
import { logout } from '@/api/auth'
import { t } from '@/i18n'

document.title = t('app.title')
const router = useRouter()

function handleAuthExpired(): void {
  clearSessionToken()
  void router.push('/login')
}

async function signOut(): Promise<void> {
  try {
    await logout()
  } finally {
    clearSessionToken()
    await router.push('/login')
  }
}

onMounted(() => window.addEventListener('auth-expired', handleAuthExpired))
onBeforeUnmount(() => window.removeEventListener('auth-expired', handleAuthExpired))
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <header class="border-b border-slate-200 bg-white">
      <nav class="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
        <RouterLink class="text-lg font-semibold" to="/">{{ t('app.title') }}</RouterLink>
        <div class="flex gap-5">
          <RouterLink to="/">{{ t('nav.home') }}</RouterLink>
          <template v-if="getSessionToken()">
            <RouterLink to="/roster">{{ t('nav.roster') }}</RouterLink>
            <RouterLink to="/tournaments">{{ t('nav.tournaments') }}</RouterLink>
            <button type="button" class="text-slate-600 hover:text-slate-900" @click="signOut">
              {{ t('nav.logout') }}
            </button>
          </template>
          <RouterLink v-else to="/about">{{ t('nav.about') }}</RouterLink>
        </div>
      </nav>
    </header>
    <main class="mx-auto max-w-5xl px-6 py-10">
      <RouterView />
    </main>
  </div>
</template>
